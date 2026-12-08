-- Active: 1796356804205@@127.0.0.1@5433@mydb
# 포스트그레 에서 pgvector 활성화
CREATE EXTENSION if NOT EXISTS vector;

# 벡터 저장할 테이블 생성
# SERIAL == autoincrement
# vector(차원) == 임베딩 모델의 출력 차원 수
CREATE Table if NOT exists rag_chunks(
    id SERIAL PRIMARY KEY  ,
    chunk_no INT ,
    content TEXT ,
    embedding vector(768) 
)

# 테이블 조회
SELECT * FROM rag_chunks;