from fastapi import FastAPI, APIRouter, Depends, UploadFile, status , Request
from fastapi.responses import JSONResponse
import os
from helpers.config import get_settings, Settings
from controllers import DataController, ProjectController, ProcessController
import aiofiles
from models import ResponseSignal
import logging
from models import ProcessRequest
from models.ProjectModel import ProjectModel 
from models.ChunkModel import ChunkModel
from models.db_schemes import DataChunk


logger = logging.getLogger('uvicorn.error')

data_router = APIRouter(
    prefix="/api/v1/data", 
    tags=["/api/v1", "data"]
)

@data_router.post("/upload/{Project_id}")
async def upload_file(
    request : Request,
    Project_id: str,
    file: UploadFile,
    app_settings: Settings = Depends(get_settings)
):

    project_model = await ProjectModel.create_instance(
         db_client= request.app.db_client
    )

    project =await project_model.get_project_or_create_one(project_id=Project_id)
    # 1. Validate the file properties
    data_controller = DataController()
    is_valid, result_signal = data_controller.validate_uploaded_file(file=file)

    if not is_valid:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"content": result_signal}
        )

    # 2. Get project path and save the file if validation passes
    project_dir_path = ProjectController().get_project_path(project_id=Project_id)
    
    # تأكد إن الـ Directory موجود عشان ميعملش خطأ
    os.makedirs(project_dir_path, exist_ok=True)
    
    file_path, file_id = data_controller.generate_uninque_filepath(orig_file_name=file.filename, project_id=Project_id)

    try:
        async with aiofiles.open(file_path, 'wb') as f:
                while chunk := await file.read(app_settings.FILE_DEFAULT_CHUNK_SIZE):
                    await f.write(chunk)

    except Exception as e:
        logger.error(f"Error while uploading file: {e}")
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                 "signal": ResponseSignal.FILE_UPLOAD_FAILED.value
                }
        )
    

    # 3. Return success response
    return JSONResponse(
        content={
            "signal": ResponseSignal.FILE_UPLOAD_SUCCESS.value,
            "file_id": file_id
       
        }

    )


@data_router.post("/process/{Project_id}")
async def process_endpoint(request : Request,Project_id : str, process_request: ProcessRequest):
     

     file_id = process_request.file_id
     chunk_size = process_request.chunk_size
     overlap = process_request.overlap
     do_reset = process_request.do_reset

     project_model = await ProjectModel.create_instance(
    db_client=request.app.db_client
)
     
     project = await project_model.get_project_or_create_one(
        project_id=Project_id
                  )


     process_controller = ProcessController(project_id = Project_id )
     file_content = process_controller.get_file_content(file_id=file_id)

     file_chunks = process_controller.process_file_content(
        #   file_content= file_content,
          file_id= file_id,
          chunk_size =chunk_size, 
          overlap_size= overlap   
     )

     if file_chunks is None or len(file_chunks)==0:
          return JSONResponse(
                      status_code=status.HTTP_400_BAD_REQUEST,
                      content = {
                           "signal" : ResponseSignal.PROCESSING_FAILED.value
                      }
                  )
    
     file_chunks_records = [
        DataChunk(
            chunk_text=chunk.page_content,
            chunk_metadata=chunk.metadata,
            chunk_order=i+1,
            chunk_project_id=project.id,
        )
        for i, chunk in enumerate(file_chunks)
    ]

     chunk_model = await ChunkModel.create_instance(
        db_client=request.app.db_client
    )

     if do_reset == 1:
        _ = await chunk_model.delete_chunks_by_project_id(
            project_id=project.id
        )

     no_records = await chunk_model.insert_many_chunks(chunks=file_chunks_records)

     return JSONResponse(
        content={
            "signal": ResponseSignal.PROCESSING_SUCCESS.value,
            "inserted_chunks": no_records
        }
    )


