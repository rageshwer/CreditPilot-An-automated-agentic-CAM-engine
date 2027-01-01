"""
This is the helper script that only has methods that we use for parsing .
"""
#=========================================================================================================================
# Importing libraries
#=========================================================================================================================
import warnings
warnings.filterwarnings('ignore')
import pandas as pd
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter,PdfFormatOption
from docling.datamodel.base_models import InputFormat
#=========================================================================================================================
# Converter pipeline config
#=========================================================================================================================
pipeline_options = PdfPipelineOptions()
pipeline_options.do_ocr = True
pipeline_options.do_table_structure = True
pipeline_options.generate_picture_images = False
pipeline_options.generate_page_images = False

converter = DocumentConverter(
    format_options = {InputFormat.PDF : PdfFormatOption(pipeline_options=pipeline_options)  
    }
)
#=========================================================================================================================
# Helper method
#=========================================================================================================================
def convert_to_md(pdf_path):
    '''
    Takes in pdf path and returns the df of the table(s) and markdown of the whole pdf file.
    '''
    document = converter.convert(pdf_path).document
    markdown = document.export_to_markdown()
    return markdown