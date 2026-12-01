import onnxruntime as ort
import io
import numpy as np
from PIL import Image, ImageOps
import uvicorn
from fastapi import FastAPI , UploadFile

# FastAPI 서버 실행
app = FastAPI()
if __name__ == "__main__" :
    uvicorn.run('onnx:app', host="127.0.0.1" , port=8000 , reload=True)

# ONNX 파일 가져오기
# session = ort.InferenceSession("코랩에서 생선한 onnx 파일명")
session = ort.InferenceSession("./day100_261201_python/best.onnx")
# ONNX 런타임 입력 텐서 이름 추출
model_name = session.get_inputs()[0].name 


@app.post("/onnx") # 자바: 타입 변수명 , # 파이썬 변수명: 타입명
async def onnx( file: UploadFile ) : # UploadFile 타입의 객체로 비동기
    image_bytes = await file.read()
    img = Image.open( io.BytesIO( image_bytes ) ).convert('RGB')
    img = ImageOps.pad( img, (640, 640), color=(114, 114, 114) )
    img = np.array( img, dtype=np.float32 ) / 255.0 # 이미지 ( H, W, C ) # 0 ~ 255 -> 0 ~ 1
    img = np.transpose( img, ( 2, 0, 1 ) )     # 이미지 ( C, H, W ) # 텐서 형식으로 변경
    tensor = np.expand_dims( img, axis=0 )     # 이미지 ( N, C, H, W ) # (배치, 채널, 높이, 가로)

    preds = session.run( None, { model_name: tensor } )[0][0]
    detections = []

# row[0] (1번째): 바운딩 박스 좌측 상단 X 좌표 (x1) — 예: 120.5
# row[1] (2번째): 바운딩 박스 좌측 상단 Y 좌표 (y1) — 예: 85.2
# row[2] (3번째): 바운딩 박스 우측 하단 X 좌표 (x2) — 예: 210.8
# row[3] (4번째): 바운딩 박스 우측 하단 Y 좌표 (y2) — 예: 190.1
# row[4] (5번째): 탐지 신뢰도 점수 (score / conf) — 예: 0.8934
# row[5] (6번째): 탐지된 클래스 번호 (class_id) — 예: 0.0

    for row in preds:
        score = float( row[4] )  # 탐지 신뢰도 점수
        class_id = int( row[5] ) # 탐지 클래스 번호 (0: helmet)

        if score >= 0.5 and class_id == 0 :
            x1 = int( row[0] )  # 좌측 상단 X 좌표
            y1 = int( row[1] )  # 좌측 상단 Y 좌표
            x2 = int( row[2] )  # 우측 하단 X 좌표
            y2 = int( row[3] )  # 우측 하단 Y 좌표

            detections.append( {
                '신뢰도' : round( score, 4 ),
                '좌표' : [ x1, y1, x2, y2 ]
            } )

    # 5) 반환
    return { '탐지개수' : len( detections ) , '탐지목록' : detections }

