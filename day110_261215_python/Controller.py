from fastapi import APIRouter
router = APIRouter()

# 서비스 메소드 가져오기
from Service import (ingest_doc , search_chunks , rag_gemini , reg_chain , rag_agent, rag_pointer, rag_delete_pointer, rag_history_pointer)


# 원문  ==>>  벡터 저장 REST
@router.post("/ingest")
async def ingest(body: dict) :
    return ingest_doc( body['contents'] )


# 질문 -> 청크 유사도 조회 REST
@router.post("/search")
async def search( body : dict ) :
    contents = body['contents']
    results = search_chunks( contents )
    return {'질문' : contents , '결과' : results}


# 질문 -> 청크 유사도 -> LLM API REST
@router.post("/rag")
async def rag(body : dict) :
    return rag_gemini( body['contents'] )


# 질문 -> 청크 유사도 -> LLM API REST ( AI 파이프라인 만들기 )
@router.post("/chain")
async def chain(body: dict) :
    return reg_chain(body['contents'])

# 랭그래프
@router.post("/agent")
async def agent( body: dict) :
    return rag_agent(body['contents'])

# 대화기록
@router.post("/pointer") # ?thread_id=채팅방번호
async def pointer(body:dict , thread_id:str) :
    return rag_pointer(body['contents'], thread_id)

# 대화삭제
@router.delete("/pointer")
async def delete_pointer(thread_id:str) :
    return rag_delete_pointer(thread_id)

# 대화 목록 조회( 전체 대화 내용 확인 )
@router.get("/pointer")
async def history_pointer(thread_id:str) :
    return rag_history_pointer(thread_id)

