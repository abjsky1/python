import uvicorn
from fastapi import FastAPI
import onnxruntime as ort
import numpy as np

# pip install langchain_text_splitters
# pip install transformers

# 서버 실행
app = FastAPI()
if __name__ == '__main__' :
    uvicorn.run( 'onnx:app' , host='127.0.0.1' , port=8000 , reload=True )

# ONNX 모델(임베딩) 로드 , 토큰나이즈
session = ort.InferenceSession("./day103_261204_python/model.onnx")
from langchain_text_splitters import RecursiveCharacterTextSplitter
from transformers import AutoTokenizer
# 임베딩 모델과 동일
tokenizer = AutoTokenizer.from_pretrained('jhgan/ko-sroberta-multitask')
splitter = RecursiveCharacterTextSplitter(
    chunk_size=150 , chunk_overlap=25 , separators=['\n\n' , '\n' , '.' , ' ' , '']
)


# Rest1 : 벡터 추출
@app.post('/ingest')
async def ingest(body : dict) :
    # http body 본문의 content 만 추출
    contents = body['contents']
    # 청크
    # 입력받은 값으로 청크들 만들기
    chunks = splitter.split_text(contents)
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

    return chunk_embedding[0].tolist()

