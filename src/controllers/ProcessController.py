import os

from .BaseController import BaseController
from .ProjectController import ProjectController

from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from models import ProcessingEnum


class ProcessController(BaseController):
    def __init__(self, project_id: str):
        super().__init__()
        self.prject_id = project_id
        self.project_path = ProjectController().get_project_path(
            project_id=project_id
        )

    def get_file_extension(self, file_id: str):
        return os.path.splitext(file_id)[-1]

    def get_file_loader(self, file_id: str):
        file_extension = self.get_file_extension(file_id=file_id)
        file_path = os.path.join(self.project_path, file_id)

        if not os.path.exists(file_path):
            return None

        if file_extension == ProcessingEnum.PDF.value:
            return PyMuPDFLoader(file_path)

        if file_extension == ProcessingEnum.TXT.value:
            return TextLoader(file_path, encoding="utf-8")

        return None

    def get_file_content(self, file_id: str):
        loader = self.get_file_loader(file_id=file_id)

        if loader is None:
            return None

        return loader.load()

    def process_file_content(
        self,
        file_id: str,
        chunk_size: int = 100,
        overlap_size: int = 20
    ):
        file_content = self.get_file_content(file_id=file_id)

        if not file_content:
            return []

        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=overlap_size,
            length_function=len
        )

        file_content_text = [
            record.page_content for record in file_content
        ]

        file_content_metadata = [
            record.metadata for record in file_content
        ]

        return text_splitter.create_documents(
            file_content_text,
            metadatas=file_content_metadata
        )