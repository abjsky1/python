# 코랩에서 학습한 ONNX 파일 추론하는 FastAPI 서버
# 첨부파일 의존성 설치 : pip install python-multipart
# 현재 파이썬 버전 확인 : py -0
# 오닉스 호환용 py3.12 설치 : winget install "Python 3.12"
# ==> 입력 구체화 : winget install --id Python.Python.3.12 -e
# ctrl_shift+p 에서 python : select Interpreter 입력후 3.12
# ONNX 런타임 의존성 설치 : pip install onnxruntime
import onnxruntime as ort
import io
import numpy as np
# pillow PIL 설치 : py -3.12 -m pip install pillow fastapi uvicorn
from PIL import Image

import uvicorn
from fastapi import FastAPI , UploadFile

# FastAPI 서버 실행
app = FastAPI()
if __name__ == "__main__" :
    uvicorn.run('onnx:app', host="127.0.0.1" , port=8000 , reload=True)

# ONNX 파일 가져오기
# session = ort.InferenceSession("코랩에서 생선한 onnx 파일명")
session = ort.InferenceSession("./day099_261130_python/convnext_custom.onnx")
# ONNX 런타임 입력 텐선 이름 추출
model_name = session.get_inputs()[0].name 

# 업로드 파일 REST
# 자바 - 타입명 변수명
# 파이썬 - 변수명 : 타입명
# UploadFile 타입의 객체로 비동기
@app.post("/onnx")
async def onnx( file : UploadFile ) :
    # 업로드된 이미지 가져오기
    image_bytes = await file.read()
    # RGB 변환 또는 리사이징
    img = Image.open( io.BytesIO( image_bytes ) ).convert('RGB').resize( (32,32) )
    # 텐서 타입과 동일한 차원으로 정규화  ex. (1,3,32,32)
    # 코랩에서 TF.to_tensor 대신에 넘파이 이용하여 정규화
    # 운영서버에 파이토치 설치 제약(=> 파이토치 경량설치 or ONNX 이용)
    # RGB 순서 변경
    # 이미지 ( H , W , C )  ==>>  이미지 ( C , H , W )
    # 0 ~ 255  ==>>  0 ~ 1
    img = np.array( img , dtype = np.float32 ) / 255.0
    img = np.transpose( img , ( 2 , 0 , 1 ) )
    # 이미지 ( 배치 , 채널 , 높이 , 가로 )
    # 이미지 (   N  ,  C  ,  H  ,  W   )
    tensor = np.expand_dims( img , axis=0 )
    # ( 배치 , 컬러 , 세로픽셀 , 가로픽셀 )
    # (   1  ,  3  ,   32   ,   32   )
    # ONNX 추론모드
    # 파이토치 대신에 onnx 런타임 사용
    # None : 모든 출력 값을 반환한다는 설정
    # [0] : 추론 이미지가 1개라서 첫번째 결과물 반환
    pred = session.run( None , {model_name:tensor} )[0]
    # 분류모델 softmax 에서 가장 큰 확률을 가진 인덱스 반환
    pred_class = int( np.argmax( pred ) )
    # 반환
    return { '추론결과' : pred_class }

