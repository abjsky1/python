import onnxruntime as ort
import numpy as np
import cv2
from PIL import Image, ImageOps
import uvicorn
from fastapi import FastAPI, UploadFile
from fastapi.responses import FileResponse

# FastAPI 서버 실행
app = FastAPI()
if __name__ == "__main__" :
    uvicorn.run('onnx:app', host="127.0.0.1" , port=8000 , reload=True)

# ONNX 파일 가져오기
session = ort.InferenceSession("./day101_261202_python/best.onnx")
# ONNX 런타임 입력 텐서 이름 추출
model_name = session.get_inputs()[0].name


@app.post("/onnx")
async def onnx( file: UploadFile ) :
    # 1) 업로드한 동영상을 파일로 저장
    with open( "temp_video.mp4", "wb" ) as f :
        f.write( await file.read() )

    # 2) 동영상 열기 + 결과 동영상 만들 준비 (원본과 같은 fps, 같은 크기)
    cap = cv2.VideoCapture( "temp_video.mp4" )
    fps = cap.get( cv2.CAP_PROP_FPS ) or 30
    w = int( cap.get( cv2.CAP_PROP_FRAME_WIDTH ) )
    h = int( cap.get( cv2.CAP_PROP_FRAME_HEIGHT ) )
    out = cv2.VideoWriter( "result_video.mp4", cv2.VideoWriter_fourcc( *"mp4v" ), fps, ( w, h ) )

    # 640 기준 좌표를 원본 좌표로 되돌릴 때 쓰는 값 (프레임 크기가 다 같아서 한 번만 계산)
    r = min( 640 / w, 640 / h )      # 축소 비율
    pad_x = ( 640 - w * r ) / 2      # 좌우 회색 여백
    pad_y = ( 640 - h * r ) / 2      # 위아래 회색 여백

    # 어느 관절끼리 선으로 이을지 (번호 쌍)
    lines = [ (0,1), (1,2), (2,3), (3,4),          # 엄지
              (0,5), (5,6), (6,7), (7,8),          # 검지
              (9,10), (10,11), (11,12),            # 중지
              (13,14), (14,15), (15,16),           # 약지
              (0,17), (17,18), (18,19), (19,20),   # 새끼
              (5,9), (9,13), (13,17) ]             # 손바닥 가로선

    while True :
        ret, frame = cap.read()      # 한 프레임 읽기
        if not ret :                 # 더 읽을 프레임이 없으면 끝
            break

        # 3) 전처리
        img = Image.fromarray( cv2.cvtColor( frame, cv2.COLOR_BGR2RGB ) )
        img = ImageOps.pad( img, (640, 640), color=(114, 114, 114) )
        img = np.array( img, dtype=np.float32 ) / 255.0
        img = np.transpose( img, ( 2, 0, 1 ) )
        tensor = np.expand_dims( img, axis=0 )

        # 4) 추론
        preds = session.run( None, { model_name: tensor } )[0][0]

        # 5) 찾은 손마다 관절 점과 선 그리기
        for row in preds :
            if row[4] >= 0.5 :
                kpts = row[6:].reshape( 21, 3 )    # 관절 21개 [x, y, 보임정도]

                # 관절 21개를 원본 좌표로 바꿔서 목록에 담기
                points = []
                for kx, ky, kv in kpts :
                    points.append( ( int( ( kx - pad_x ) / r ), int( ( ky - pad_y ) / r ), kv ) )

                # 선 먼저 그리기 (점이 선 위에 오도록)
                for a, b in lines :
                    if points[a][2] >= 0.5 and points[b][2] >= 0.5 :     # 두 점 다 보일 때만
                        cv2.line( frame, points[a][:2], points[b][:2], ( 255, 255, 255 ), 2 )   # 흰 선

                # 점 그리기
                for x, y, v in points :
                    if v >= 0.5 :
                        cv2.circle( frame, ( x, y ), 4, ( 0, 0, 255 ), -1 )   # 빨간 점

        out.write( frame )           # 점 찍은 프레임을 결과 동영상에 추가

    cap.release()
    out.release()

    # 6) 결과 동영상 반환
    return FileResponse( "result_video.mp4", media_type="video/mp4", filename="result_video.mp4" )