import onnxruntime as ort
import numpy as np

# 라이브러리 설치
# pip install psycopg2-binary pgvector

# ONNX 모델(임베딩) 로드 , 토큰나이즈
session = ort.InferenceSession("./day103_261204_python/model.onnx")
from langchain_text_splitters import RecursiveCharacterTextSplitter
from transformers import AutoTokenizer
# 임베딩 모델과 동일
tokenizer = AutoTokenizer.from_pretrained('jhgan/ko-sroberta-multitask')
splitter = RecursiveCharacterTextSplitter(
    chunk_size=150 , chunk_overlap=25 , separators=['\n\n' , '\n' , '.' , ' ' , '']
)

# 1. 청킹
# 2. 토큰나이즈
# 3. 임베딩
# 4. 평균풀링

# 토큰나이즈 임베딩 평균풀링
def get_embedding( chunks ) :
    # 토큰나이즈
    encoded = tokenizer(chunks , padding=True , truncation=True , max_length=128 , return_tensors='np' )
    # 임베딩(onnx) + 평균풀링
    onnx_inputs = {'input_ids' : encoded['input_ids'].astype(np.int64) , 'attention_mask' : encoded['attention_mask']}

    # 코랩(pt-토치) : model_output = model(**encoded) 
    embedding = session.run(None , onnx_inputs)[0]

    # 평균풀링
    # 코랩(pt-토치) : attention_mask.unsqueeze(-1).expand(model_output.last_hidden_state.size()).float()
    # np.expand_dims() : 넘파이 차원확장 함수
    # axis = -1 : 마지막 축에 추가
    mask_expended = np.expand_dims( onnx_inputs['attention_mask'] , axis = -1 ).astype(np.float32)

    # 1. 유효한 단어만 추출
    # 코랩(pt-토치) : torch.sum(model_output.last_hidden_state * mask_expended , dim=1)
    sum_embeded = np.sum(embedding * mask_expended , axis = 1) / np.sum(mask_expended , axis = 1)

    # 2. 평균풀링
    # 코랩(pt-토치) : torch.clamp( mask_expended.sum(dim=1) , min=1e-9 , max=None )
    sum_mask = np.clip( np.sum(mask_expended , axis = 1) , a_min=1e-9 , a_max=None )
    chunk_embedding = sum_embeded / sum_mask

    return chunk_embedding

# 벡터 DB 연동
import psycopg2
from pgvector.psycopg2 import register_vector
DB_CONFIG = { 'host' : '127.0.0.1' , 'port' : 5433 , 'dbname' : 'mydb' , 'user' : 'root' , 'password' : "1234" }

# 원문  ==>>  벡터 저장 REST
def ingest_doc(contents) :
    # 청킹
    chunks = splitter.split_text( contents )
    # 토큰나이즈/임베딩/평균풀링
    vectors = get_embedding( chunks )
    # 벡터 DB 연동
    conn = psycopg2.connect( **DB_CONFIG )
    register_vector( conn )
    # SQL 작성
    # DAO 와 비슷 : 연결 conn -> 조작 Prepared -> 결과 ResultSet
    # Pyhon 에서 : 연결 conn -> 조작 cursor -> 결과 ResultSet
    with conn.cursor() as cur :
        # cur.executemany( SQL , [값 , 값 , 값] )
        cur.executemany( 
            "insert into rag_chunks( chunk_no , content , embedding ) values( %s , %s , %s )" ,
            [ (i+1 , chunks[i] , vectors[i]) for i in range( len(chunks) ) ] 
        )
    # SQL 완료
    conn.commit()
    # 벡터 DB 연결 종료
    conn.close()

    return { "저장건수" : len(chunks) }

# 유사도 조회
def search_chunks( contents ) :
    # 질문 한 개 - 2차원리스트로 전달하고 1차원으로 반환받기
    vector = get_embedding( [contents] )[0]
    # 벡터 DB 연동
    conn = psycopg2.connect( **DB_CONFIG )
    register_vector(conn)
    # SQL 작성
    with conn.cursor() as cur :
        # 기존임베딩 <=> 비교임베딩 : 유사도 기호 , [ 1:가깝다 , 0:멀다 ]
        cur.execute( 
            """
            select chunk_no , content , 1 - ( embedding <=> %s ) from rag_chunks order by embedding <=> %s limit 3
            """, ( vector , vector )
        )
    # SQL 결과
        rows = cur.fetchall()

    conn.close()
    # 반환
    # 조회된 레코드들을 리스트내포로 딕셔너리 리스트
    # row[0] : 현재 반복중인 레코드들의 첫번째 열 = chunk_no
    # row[1] : 현재 반복중인 레코드들의 두번째 열 = content
    # row[2] : 현재 반복중인 레코드들의 세번째 열 = 1 - ( embedding <=> %s )
    return [ { '청크번호' : row[0] , '원문' : row[1] , '유사도' : row[2] } for row in rows ]

# LLM API 호출하여 RAG
# 제미나이 모델 API 설치
# pip install langchain_google_genai
from langchain_google_genai import ChatGoogleGenerativeAI
# API KEY 발급
GEMINI_API_KEY = ""
# 모델 설정
LLM = ChatGoogleGenerativeAI(
    model = "gemini-3.5-flash-lite",
    google_api_key = GEMINI_API_KEY,
    # temperature=0.0 : 창의성 억제 0 으로 하여금 내부 자료만 참고
    temperature=0.0
)

def rag_gemini(contents) :
    # LLM 참고할 유사한 청크 찾기
    results = search_chunks(contents)
    # 청크 자료 정리
    contents_text = ""
    for r in results :
        contents_text += f'-[청크 : {r['청크번호']} , 유사도 : {r['유사도']} , 원문 : {r['원문']}]\n'
    # 프롬프트 작성
    prompt_text = f""" 
        아래 [참고 문서] 만을 근거로 사용자의 [질문]에 정확하게 답변한다.
        참고 문서에 없는 내용은 추측하지 말고 '제공된 문서에 관련 정보를 찾을 수 없습니다.' 라고 답변한다.
        [참고 문서] : {contents_text}
        [질문] : {contents}
        """
    # LLM 실행
    # LLM.invoke( 프롬프트 )
    response = LLM.invoke( prompt_text )
    # LLM 결과
    # response.content
    answer = response.content[0]['text']
    return { '질문' : contents , '답변' : answer , '참고문서' : results }


# 파이프라인 만들기
# 프롬프트 -> LLM -> 파싱
# 라이브러리 설치 : pip install langchain_core
# 프롬프트 : 시스템과 질문 구분하는 템플릿 지원
from langchain_core.prompts import ChatPromptTemplate
rag_prompt = ChatPromptTemplate.from_messages([
    ("system", "아래 [참고 문서] 만을 근거로 사용자의 [질문]에 정확하게 답변한다. 참고 문서에 없는 내용은 추측하지 말고 '제공된 문서에 관련 정보를 찾을 수 없습니다.' 라고 답변한다. [참고 문서] : {contents_text}"),
    ("human", "{contents}")
])

# 체인 순서 정하기
# 프롬프트 -> LLM -> 파싱
from langchain_core.output_parsers import StrOutputParser
lang_chain = rag_prompt | LLM | StrOutputParser()

def reg_chain(contents) :
    # 질문에 따른 유사도 비슷한 청크 찾기
    results = search_chunks(contents)    
    # 여러개 청크들을 한 문장(하나의 프롬프트)으로 만들기
    contents_text = ""
    for r in results :
        contents_text += f'-[청크 : {r['청크번호']} , 유사도 : {r['유사도']} , 원문 : {r['원문']}]\n'
    # 체인 사용
    answer = lang_chain.invoke( { 'contents_text' : contents_text , 'contents' : contents } )

    # 결과
    return { '질문' : contents , '답변' : answer , '참고문서' : results }


###---------------------------------------------------------------------------

# 랭그래프에서 사용할 도구 만들기
from langchain_core.tools import tool

# 도구1 
# LLM 이 사용 가능하도록 다양한 함수/기능제공/MCP(다른 서버 연결)
@tool
def search_rag(contents) :
    # !중요!
    # """LLM 이 해당 tool(도구) 사용해야하는 판단 근거 설명""" 
    """사내 규정 , 사내 보안 수칙 , 교환 및 반품 정책 , 배송 안내 등 내부 문서를 검색할 때 사용합니다."""
    # LLM 참고할 유사한 청크 찾기
    results = search_chunks(contents)
    # 청크자료 정리 - 유사도,원문,출처 포함
    content_text = ""
    for r in results :
        if r['유사도'] >= 0.35 :    
            contents_text += f'-[청크 : {r['청크번호']} , 유사도 : {r['유사도']} , 원문 : {r['원문']}]\n'
    if contents_text == "" :
        return "제공된 문서에 관련 정보를 찾을 수 없습니다."
    return contents_text

@tool
def shopping_fee( order_amount , island ) :
    """주문 금액(order_amount)과 제주/도서산간 여부(island)를 받아서 최종 배송비를 계산할 때 사용합니다."""
    base_fee = 0 if order_amount >= 50000 else 3000
    extra_fee = 3000 if island else 0 
    return f'총 배송비 : {base_fee + extra_fee}원 (추가비용 : {extra_fee}원)'

### 여러가지 @tool 함수 만들어서 LLM 해당 tool 사용해야 할 이유/근거 명시
# 리스트에 여러개 tool 함수 담아준다.
tools = [ search_rag , shopping_fee ]
# LLM 사용 가능하도록 tools(리스트) 전달
LLM_WITH_TOOLS = LLM.bind_tools(tools)















