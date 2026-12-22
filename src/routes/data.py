# from fastapi import APIRouter, Depends, UploadFile, status, Request
# from fastapi.responses import JSONResponse
# from bson import ObjectId
# from bson.errors import InvalidId
# import os
# import aiofiles
# import logging

# from helpers.config import get_settings, Settings
# from controllers import DataController, ProjectController, ProcessController
# from models import ResponseSignal, ProcessRequest
# from models.Enums.AssetTypeEnum import AssetTypeEnum
# from models.ProjectModel import ProjectModel
# from models.ChunkModel import ChunkModel
# from models.AssetModel import AssetModel
# from models.db_schemes import DataChunk, Asset


# logger = logging.getLogger("uvicorn.error")

# data_router = APIRouter(
#     prefix="/api/v1/data",
#     tags=["/api/v1", "data"]
# )


# @data_router.post("/upload/{Project_id}")
# async def upload_file(
#     request: Request,
#     Project_id: str,
#     file: UploadFile,
#     app_settings: Settings = Depends(get_settings)
# ):

#     # 1. Get or create project
#     project_model = await ProjectModel.create_instance(
#         db_client=request.app.db_client
#     )

#     project = await project_model.get_project_or_create_one(
#         project_id=Project_id
#     )

#     # 2. Validate uploaded file
#     data_controller = DataController()

#     is_valid, result_signal = data_controller.validate_uploaded_file(
#         file=file
#     )

#     if not is_valid:
#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={"content": result_signal}
#         )

#     # 3. Create project directory
#     project_dir_path = ProjectController().get_project_path(
#         project_id=Project_id
#     )

#     os.makedirs(project_dir_path, exist_ok=True)

#     file_path, file_id = data_controller.generate_uninque_filepath(
#         orig_file_name=file.filename,
#         project_id=Project_id
#     )

#     # 4. Save uploaded file
#     try:
#         async with aiofiles.open(file_path, "wb") as f:
#             while chunk := await file.read(
#                 app_settings.FILE_DEFAULT_CHUNK_SIZE
#             ):
#                 await f.write(chunk)

#     except Exception as e:
#         logger.exception("Error while uploading file")

#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={
#                 "signal": ResponseSignal.FILE_UPLOAD_FAILED.value,
#                 "error": str(e)
#             }
#         )

#     # 5. Save asset information in MongoDB
#     asset_model = await AssetModel.create_instance(
#         db_client=request.app.db_client
#     )

#     asset_resource = Asset(
#         asset_project_id=project.id,
#         asset_type=AssetTypeEnum.FILE.value,
#         asset_name=file_id,
#         asset_size=os.path.getsize(file_path)
#     )

#     asset_record = await asset_model.create_asset(
#         asset=asset_resource
#     )

#     # 6. Return success
#     return JSONResponse(
#         content={
#             "signal": ResponseSignal.FILE_UPLOAD_SUCCESS.value,
#             "file_id": str(asset_record.id)
#         }
#     )


# @data_router.post("/process/{Project_id}")
# async def process_endpoint(
#     request: Request,
#     Project_id: str,
#     process_request: ProcessRequest
# ):

#     # file_id = process_request.file_id
#     chunk_size = process_request.chunk_size
#     overlap = process_request.overlap
#     do_reset = process_request.do_reset

#     # 1. Get project
#     project_model = await ProjectModel.create_instance(
#         db_client=request.app.db_client
#     )

#     project = await project_model.get_project_or_create_one(
#         project_id=Project_id
#     )





#     # 2. Get actual file name from MongoDB
#     try:
#         asset_object_id = ObjectId(file_id)
#     except (InvalidId, TypeError):
#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={
#                 "signal": "Invalid file ID"
#             }
#         )

#     asset_model = await AssetModel.create_instance(
#         db_client=request.app.db_client
#     )

#     asset_record = await asset_model.collection.find_one({
#         "_id": asset_object_id,
#         "asset_project_id": project.id,
#         "asset_type": AssetTypeEnum.FILE.value
#     })

#     if asset_record is None:
#         return JSONResponse(
#             status_code=status.HTTP_404_NOT_FOUND,
#             content={
#                 "signal": "File not found"
#             }
#         )

#     # This is the real saved file name, not the MongoDB ID
#     actual_file_name = asset_record["asset_name"]

#     # 3. Process file
#     process_controller = ProcessController(
#         project_id=Project_id
#     )

#     try:
#         file_chunks = process_controller.process_file_content(
#             file_id=actual_file_name,
#             chunk_size=chunk_size,
#             overlap_size=overlap
#         )

#     except Exception as e:
#         logger.exception("File processing error")

#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={
#                 "signal": "File processing failed",
#                 "error": str(e)
#             }
#         )

#     # 4. Check extracted chunks
#     if not file_chunks:
#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={
#                 "signal": "File contains no extractable text"
#             }
#         )

#     # 5. Convert chunks to database records
#     file_chunks_records = [
#         DataChunk(
#             chunk_text=chunk.page_content,
#             chunk_metadata=chunk.metadata,
#             chunk_order=i + 1,
#             chunk_project_id=project.id
#         )
#         for i, chunk in enumerate(file_chunks)
#     ]

#     # 6. Initialize Chunk Model
#     chunk_model = await ChunkModel.create_instance(
#         db_client=request.app.db_client
#     )

#     # 7. Reset old chunks if requested
#     if do_reset == 1:
#         await chunk_model.delete_chunks_by_project_id(
#             project_id=project.id
#         )

#     # 8. Insert new chunks
#     try:
#         no_records = await chunk_model.insert_many_chunks(
#             chunks=file_chunks_records
#         )

#     except Exception as e:
#         logger.exception("Error inserting chunks into MongoDB")

#         return JSONResponse(
#             status_code=status.HTTP_400_BAD_REQUEST,
#             content={
#                 "signal": "Chunk insertion failed",
#                 "error": str(e)
#             }
#         )

#     # 9. Return success
#     return JSONResponse(
#         content={
#             "signal": ResponseSignal.PROCESSING_SUCCESS.value,
#             "inserted_chunks": no_records
#         }
#     )





from fastapi import APIRouter, Depends, UploadFile, status, Request
from fastapi.responses import JSONResponse
from bson import ObjectId
from bson.errors import InvalidId
import os
import aiofiles
import logging

from helpers.config import get_settings, Settings
from controllers import DataController, ProjectController, ProcessController
from models import ResponseSignal, ProcessRequest
from models.Enums.AssetTypeEnum import AssetTypeEnum
from models.ProjectModel import ProjectModel
from models.ChunkModel import ChunkModel
from models.AssetModel import AssetModel
from models.db_schemes import DataChunk, Asset


logger = logging.getLogger("uvicorn.error")

data_router = APIRouter(
    prefix="/api/v1/data",
    tags=["/api/v1", "data"]
)


@data_router.post("/upload/{Project_id}")
async def upload_file(
    request: Request,
    Project_id: str,
    file: UploadFile,
    app_settings: Settings = Depends(get_settings)
):

    # 1. Get or create project
    project_model = await ProjectModel.create_instance(
        db_client=request.app.db_client
    )

    project = await project_model.get_project_or_create_one(
        project_id=Project_id
    )

    # 2. Validate uploaded file
    data_controller = DataController()

    is_valid, result_signal = data_controller.validate_uploaded_file(
        file=file
    )

    if not is_valid:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"content": result_signal}
        )

    # 3. Create project directory
    project_dir_path = ProjectController().get_project_path(
        project_id=Project_id
    )

    os.makedirs(project_dir_path, exist_ok=True)

    file_path, file_id = data_controller.generate_uninque_filepath(
        orig_file_name=file.filename,
        project_id=Project_id
    )

    # 4. Save uploaded file
    try:
        async with aiofiles.open(file_path, "wb") as f:
            while chunk := await file.read(
                app_settings.FILE_DEFAULT_CHUNK_SIZE
            ):
                await f.write(chunk)

    except Exception as e:
        logger.exception("Error while uploading file")

        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "signal": ResponseSignal.FILE_UPLOAD_FAILED.value,
                "error": str(e)
            }
        )

    # 5. Save asset information in MongoDB
    asset_model = await AssetModel.create_instance(
        db_client=request.app.db_client
    )

    asset_resource = Asset(
        asset_project_id=project.id,
        asset_type=AssetTypeEnum.FILE.value,
        asset_name=file_id,
        asset_size=os.path.getsize(file_path)
    )

    asset_record = await asset_model.create_asset(
        asset=asset_resource
    )

    return JSONResponse(
        content={
            "signal": ResponseSignal.FILE_UPLOAD_SUCCESS.value,
            "file_id": str(asset_record.id)
        }
    )


@data_router.post("/process/{Project_id}")
async def process_endpoint(
    request: Request,
    Project_id: str,
    process_request: ProcessRequest
):

    chunk_size = process_request.chunk_size
    overlap = process_request.overlap
    do_reset = process_request.do_reset
    file_id = process_request.file_id

    # 1. Get project
    project_model = await ProjectModel.create_instance(
        db_client=request.app.db_client
    )

    project = await project_model.get_project_or_create_one(
        project_id=Project_id
    )

    # 2. Get project assets
    asset_model = await AssetModel.create_instance(
        db_client=request.app.db_client
    )

    project_files = []

    # If file_id is provided, process only this file
    if file_id:

        try:
            asset_object_id = ObjectId(file_id)

        except (InvalidId, TypeError):
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={
                    "signal": "Invalid file ID"
                }
            )

        asset_record = await asset_model.collection.find_one({
            "_id": asset_object_id,
            "asset_project_id": project.id,
            "asset_type": AssetTypeEnum.FILE.value
        })

        if asset_record is None:
            return JSONResponse(
                status_code=status.HTTP_404_NOT_FOUND,
                content={
                    "signal": "File not found"
                }
            )

        project_files = [Asset(**asset_record)]

    # If file_id is not provided, process all project files
    else:

        project_files = await asset_model.get_all_project_assets(
            asset_project_id=project.id,
            asset_type=AssetTypeEnum.FILE.value
        )

    # 3. Check if project has files
    if not project_files:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "signal": "No files found in this project"
            }
        )

    # 4. Initialize processing controller
    process_controller = ProcessController(
        project_id=Project_id
    )

    file_chunks_records = []
    no_files = 0

    # 5. Process every selected file
    for asset_record in project_files:

        actual_file_name = asset_record.asset_name

        try:
            file_chunks = process_controller.process_file_content(
                file_id=actual_file_name,
                chunk_size=chunk_size,
                overlap_size=overlap
            )

        except Exception:
            logger.exception(
                f"Error while processing file: {actual_file_name}"
            )
            continue

        if not file_chunks:
            logger.warning(
                f"No chunks extracted from file: {actual_file_name}"
            )
            continue

        # 6. Convert chunks into DataChunk objects
        current_file_records = [
            DataChunk(
                chunk_text=chunk.page_content,
                chunk_metadata=chunk.metadata,
                chunk_order=i + 1,
                chunk_project_id=project.id,
                chunk_asset_id=asset_record.id
            )
            for i, chunk in enumerate(file_chunks)
        ]

        file_chunks_records.extend(current_file_records)
        no_files += 1

    # 7. Check processing results
    if not file_chunks_records:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "signal": "File processing failed",
                "message": "No chunks were extracted from the selected files"
            }
        )

    # 8. Initialize Chunk Model
    chunk_model = await ChunkModel.create_instance(
        db_client=request.app.db_client
    )

    # 9. Delete old chunks if reset is requested
    if do_reset == 1:
        await chunk_model.delete_chunks_by_project_id(
            project_id=project.id
        )

    # 10. Insert all new chunks
    try:
        no_records = await chunk_model.insert_many_chunks(
            chunks=file_chunks_records
        )

    except Exception as e:
        logger.exception("Error inserting chunks into MongoDB")

        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={
                "signal": "Chunk insertion failed",
                "error": str(e)
            }
        )

    # 11. Return success
    return JSONResponse(
        content={
            "signal": ResponseSignal.PROCESSING_SUCCESS.value,
            "inserted_chunks": no_records,
            "processed_files": no_files
        }
    )
