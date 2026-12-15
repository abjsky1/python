import onnxruntime as ort
import numpy as np

import os
from dotenv import load_dotenv
load_dotenv()
# API KEY 발급
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]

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
# @tool
# def search_rag(contents:str) :
#     # !중요!
#     # """LLM 이 해당 tool(도구) 사용해야하는 판단 근거 설명""" 
#     """사내 규정 , 사내 보안 수칙 , 교환 및 반품 정책 , 배송 안내 등 내부 문서를 검색할 때 사용합니다."""
#     # LLM 참고할 유사한 청크 찾기
#     results = search_chunks(contents)
#     # 청크자료 정리 - 유사도,원문,출처 포함
#     contents_text = ""
#     for r in results :
#         if r['유사도'] >= 0.35 :    
#             contents_text += f'-[청크 : {r['청크번호']} , 유사도 : {r['유사도']} , 원문 : {r['원문']}]\n'
#     if contents_text == "" :
#         return "제공된 문서에 관련 정보를 찾을 수 없습니다."
#     return contents_text

# @tool
# def shopping_fee( order_amount:int , island:bool ) :
#     """주문 금액(order_amount)과 제주/도서산간 여부(island)를 받아서 최종 배송비를 계산할 때 사용합니다."""
#     base_fee = 0 if order_amount >= 50000 else 3000
#     extra_fee = 3000 if island else 0 
#     return f'총 배송비 : {base_fee + extra_fee}원 (추가비용 : {extra_fee}원)'

# ### 여러가지 @tool 함수 만들어서 LLM 해당 tool 사용해야 할 이유/근거 명시
# # 리스트에 여러개 tool 함수 담아준다.
# tools = [ search_rag , shopping_fee ]
# # LLM 사용 가능하도록 tools(리스트) 전달
# LLM_WITH_TOOLS = LLM.bind_tools(tools)


# # 랭그래프 구성
# # 상태 준비 : 현재 대화 상태(state/여러 툴 상태 공유) 받아 LLM 다음 행동 결정하는 노드
# from langchain_core.messages import SystemMessage
# def agent_node(state) :
#     sys_msg = SystemMessage( content = """사내 규정 및 고객 응대 AI 에이전트입니다. 질문에 답하기 위해 필요한 도구(search_rag, shopping_fee)를 적극 활용하고, 문서 검색 결과가 없으면 추측하지 말고 찾을 수 없다고 답변하세요.""")
#     # 시스템 메세지와 누적된 대화내역 함께 전달 
#     # .invoke : LLM 실행
#     response = LLM_WITH_TOOLS.invoke( [sys_msg] + state['messages'] )
#     return {"messages" : [response] }

# # 5-5) 에이전트 실행 서비스
# from langchain_core.messages import HumanMessage
# def rag_agent(contents):
#     # 정의한 그래프 플로우 가지고 LLM 시작
#     # HumanMessage(content = 사용자의 프롬프트) : 사용자 질문/프롬프트 최소 실행
#     # config={"recursion_limit" : 5} : 에이전트가 툴 사용하는 반복 수 5~10 정도로 설정
#     result = agent_graph.invoke( { "messages" : [HumanMessage(content=contents)] }, config={"recursion_limit" : 5} )

#     answer = result['messages'][-1].content
#     if isinstance( answer , list ) :
#         answer = answer[0]['text'] 
#     return answer
# #   return result['messages'][-1].text

# #   answer = result["messages"][-1].content
# #   # Gemini 응답 형태가 리스트일 경우 텍스트만 추출
# #   if isinstance(answer, list):
# #     answer = answer[0]['text']

# #   used_tools 반환 로직을 활용하면 프론트 화면에서 "어떤 @tool 2개가 실제로 실행되었는지" 뱃지/로그로 바로 눈으로 확인할 수 있음
# #   used_tools = []
# #   for msg in result["messages"]:
# #     if hasattr(msg, "tool_calls") and msg.tool_calls:
# #       for tc in msg.tool_calls:
# #         used_tools.append({"도구명": tc["name"], "입력인자": tc["args"]})
# #   return {'질문': contents, '답변': answer , "사용도구": used_tools }


# # 실행확인 : 도커에서 PGVECTOR 실행
# # 주의 : 
# #   - tool 메소드에서 타입 꼭 명시 , 변수명 : 타입명 
# #   - 루프제한


@tool
def search_rag(contents: str):
    """국내 증시(코스피, 코스닥) 시황, 유망 섹터, 세금/배당 규정, 투자 리스크 등 사전에 저장된 국장 문서를 검색할 때 사용합니다."""
    results = search_chunks(contents)
    contents_text = ""
    for r in results:
        if r['유사도'] >= 0.35:
            contents_text += f"-[청크 : {r['청크번호']} , 유사도 : {r['유사도']} , 원문 : {r['원문']}]\n"
    if contents_text == "":
        return "제공된 문서에 관련 정보를 찾을 수 없습니다."
    return contents_text

@tool
def get_kr_stock_quote(stock_name: str) -> str:
    """국내 상장 종목명(예: 삼성전자, SK하이닉스, 현대차, 한화에어로스페이스, 에코프로, NAVER)을 입력받아 현재가, 등락률, PER, PBR, 배당수익률, 외국인 수급 현황을 조회할 때 사용합니다."""
    stock_db = {
        "삼성전자": {"시장": "KOSPI", "현재가": 56800, "등락률": "+1.43%", "PER": 11.2, "PBR": 1.05, "배당수익률": "2.54%", "외국인수급": "순매수 (+120만주)"},
        "SK하이닉스": {"시장": "KOSPI", "현재가": 184500, "등락률": "+2.78%", "PER": 9.8, "PBR": 1.82, "배당수익률": "0.65%", "외국인수급": "순매수 (+45만주)"},
        "현대차": {"시장": "KOSPI", "현재가": 224000, "등락률": "+1.82%", "PER": 4.9, "PBR": 0.62, "배당수익률": "5.13%", "외국인수급": "순매수 (+18만주)"},
        "한화에어로스페이스": {"시장": "KOSPI", "현재가": 342000, "등락률": "+3.17%", "PER": 21.4, "PBR": 3.40, "배당수익률": "0.52%", "외국인수급": "순매수 (+9만주)"},
        "에코프로": {"시장": "KOSDAQ", "현재가": 68400, "등락률": "-2.15%", "PER": 0.0, "PBR": 3.12, "배당수익률": "0.00%", "외국인수급": "순매도 (-32만주)"},
        "NAVER": {"시장": "KOSPI", "현재가": 203500, "등락률": "+0.74%", "PER": 18.6, "PBR": 1.31, "배당수익률": "0.59%", "외국인수급": "보합"},
    }
    aliases = {
        "삼전": "삼성전자",
        "하이닉스": "SK하이닉스",
        "에스케이하이닉스": "SK하이닉스",
        "현대자동차": "현대차",
        "한화에어로": "한화에어로스페이스",
        "네이버": "NAVER",
    }
    key = stock_name.strip().replace(" ", "")
    upper_map = {k.upper(): k for k in stock_db}
    upper_alias = {k.upper(): v for k, v in aliases.items()}
    target = upper_map.get(key.upper()) or upper_alias.get(key.upper())

    if not target:
        return f"'{stock_name}' 종목 시세를 찾을 수 없습니다. 조회 가능 종목: {', '.join(stock_db.keys())}"

    info = stock_db[target]
    return (
        f"[{target} ({info['시장']})] 현재가: {info['현재가']:,}원 | "
        f"등락률: {info['등락률']} | PER: {info['PER']}배 | PBR: {info['PBR']}배 | "
        f"배당수익률: {info['배당수익률']} | 외국인 수급: {info['외국인수급']}"
    )


@tool
def calc_kr_trade_profit(buy_price: int, sell_price: int, quantity: int, market: str = "KOSPI") -> str:
    """국내 주식 매수단가(buy_price), 매도단가(sell_price), 매매수량(quantity), 시장구분(market: 'KOSPI' 또는 'KOSDAQ')을 입력받아 증권거래세와 위탁수수료를 반영한 세후 순손익 및 수익률을 계산할 때 사용합니다."""
    if buy_price <= 0 or sell_price <= 0 or quantity <= 0:
        return "매수단가, 매도단가, 수량은 모두 1 이상이어야 합니다."

    mkt = market.strip().upper()
    if mkt in ("코스피", "KOSPI"):
        mkt = "KOSPI"
    elif mkt in ("코스닥", "KOSDAQ"):
        mkt = "KOSDAQ"
    else:
        return "market은 'KOSPI' 또는 'KOSDAQ'만 입력할 수 있습니다."

    tax_rate = 0.0015   # 증권거래세 예시 기준 (0.15%)
    fee_rate = 0.00015  # 온라인 위탁수수료 예시 기준 (0.015%)
    buy_total = buy_price * quantity
    sell_total = sell_price * quantity
    buy_fee = round(buy_total * fee_rate)
    sell_fee = round(sell_total * fee_rate)
    trade_tax = round(sell_total * tax_rate)

    total_cost = buy_fee + sell_fee + trade_tax
    net_profit = (sell_total - buy_total) - total_cost
    profit_rate = (net_profit / buy_total) * 100

    return (
        f"[{mkt} 매매 손익 계산]\n"
        f"- 매수금액: {buy_total:,}원 / 매도금액: {sell_total:,}원\n"
        f"- 제비용(수수료+거래세): {total_cost:,}원 (매수수수료 {buy_fee:,}원, 매도수수료 {sell_fee:,}원, 거래세 {trade_tax:,}원)\n"
        f"- 세후 순손익: {net_profit:+,}원 (수익률: {profit_rate:+.2f}%)"
    )


tools = [search_rag, get_kr_stock_quote, calc_kr_trade_profit]
LLM_WITH_TOOLS = LLM.bind_tools(tools)

from langchain_core.messages import SystemMessage
def agent_node(state):
    sys_msg = SystemMessage(
        content="""당신은 국내 증시(코스피/코스닥) 시황 및 주식 상담 AI 에이전트입니다.
질문에 답하기 위해 필요한 도구(search_rag, get_kr_stock_quote, calc_kr_trade_profit)를 적극 활용하세요.
시황·전망·리스크는 search_rag로 검색하고, 종목 시세/PER/수급은 get_kr_stock_quote, 매수/매도 손익 계산은 calc_kr_trade_profit을 반드시 호출해 정확히 계산하세요.
문서 검색 결과가 없는 내용은 추측하지 말고 찾을 수 없다고 답변하세요."""
    )
    response = LLM_WITH_TOOLS.invoke([sys_msg] + state['messages'])
    return {"messages": [response]}


# 상태 배치
# 툴 흐름 연결
# 실행

# 상태 (그래프) 배치
# 라이브러리 설치 : pip install langgraph
from langgraph.graph import MessagesState, StateGraph
# 메세지 상태 구조를 사용하는 랭그래프 워크플로우 객체 생성
workflow = StateGraph(MessagesState)
# 'agent' 라는 이름으로 LLM 판단하고 상태 그래프 등록
workflow.add_node( 'agent' , agent_node )

# 툴 흐름 연결 
from langgraph.prebuilt import ToolNode , tools_condition
# ToolNode(내가 만든 툴 리스트)
workflow.add_node( 'tools' , ToolNode(tools) )

from langgraph.graph import START
# 랭그래프가 시작하면 연결할 노드 이름
workflow.add_edge( START , 'agent' )

# 호출이 있으면 tool(도구) 사용 , 없으면 분기 종료 < LLM 분기 판단 직접 >
workflow.add_conditional_edges( 'agent' , tools_condition )

# tools(도구) 노드 실행 이후 "agent" 순환
workflow.add_edge("tools", "agent")       
agent_graph = workflow.compile()

from langchain_core.messages import HumanMessage

def rag_agent(contents):
    result = agent_graph.invoke(
        {"messages": [HumanMessage(content=contents)]},
        config={"recursion_limit": 10},
    )

    answer = result["messages"][-1].content
    if isinstance(answer, list):
        answer = answer[0]["text"]

    return answer


# 채팅 상태 기억하는 에이전트
# 라이브러리 설치 : pip install langgraph-checkpoint-postgres "psycopg[binary]"
# DB 연결
# 트랜잭션 : 여러개의 Insert/Update/Delete 하나의 논리로 묶어서 하나라도 실패하면 ROLLBACK 모두 성공하면 Commit
from psycopg import Connection
from psycopg.rows import dict_row
# dict_row : 조회/저장 상태 딕셔너리 직렬화(변경)
pg_conn = Connection.connect(**DB_CONFIG , autocommit=True , row_factory=dict_row)

# 랭그래프 대화 상태를 연동한 DB에 저장하고 체크포인트 불러오기
from langgraph.checkpoint.postgres import PostgresSaver
memory = PostgresSaver(pg_conn)
# 최초 실행시 기록 저장을 위한 체크포인트 테이블 자동 생성
memory.setup()
# checkpoint : 랭그래프 안에 각 단계의 스냅샵(상태저장)
# checkpoint_blobs : 메세지들을 직렬화하여 바이트로 저장
# checkpoint_writes : 노드가 실행되는 동안 중간 작업 저장
# checkpoint_migrations : 변경 이력을 관리
chat_agent_graph = workflow.compile( checkpointer = memory )

def rag_pointer( contents , thread_id:str ) :
    # 사용자의 질문
    result = chat_agent_graph.invoke(   
        { 'messages' : [HumanMessage(content=contents)] },
        # thread_id : 대화 기록에 세션 구분식별자, 주로 회원 PK 또는 채팅방 번호
        config={ 'configurable' : { 'thread_id' : thread_id } , 'recursion_limit' : 10 } 
    )
    answer = result["messages"][-1].content
    if isinstance(answer, list):
        answer = answer[0]["text"]

    return { '세션ID' : thread_id , '질문' : contents , '답변' : answer }

def rag_delete_pointer( thread_id:str ) :
    # 대화 메모리에서 특정한 스레드/세션 삭제
    # memory.delete_thread( 삭제할 스레드 값 )
    memory.delete_thread( thread_id )
    return { '상태' : '삭제완료' }


# 화면이 초기화되는 경우
def rag_history_pointer( thread_id:str ) :
    # chat_agent_graph.get_state() : 
    state = chat_agent_graph.get_state( { 'configurable' : {'thread_id' : thread_id} } )
    # type:human 사람
    # type:ai 답변
    
    # 대화내역이 없으면
    if not state.values or 'messages' not in state.values :
        return { '총 메세지수' : 0 , '대화목록' : [ ] }

    # 대화내역이 있으면
    history = [ ]
    for msg in state.values['messages'] :
        # 메세지 타입이 human 이면
        if msg.type == 'human' :
            history.append( {'역할' : 'user' , '내용' : msg.content} )
        # 메세지 타입이 ai 이면
        elif msg.type == 'ai' :
            if not msg.content :
                continue
            text = msg.content[0]['text'] if isinstance(msg.content , list) else msg.content
            history.append( { '역할' : 'assistant' , '내용' : text} )

    return {'총 메세지수' : len(history) , '대화목록' : history}