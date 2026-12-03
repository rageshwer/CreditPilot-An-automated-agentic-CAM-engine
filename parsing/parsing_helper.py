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
# Helper methods
#=========================================================================================================================
def convert_to_df_md(pdf_path):
    '''
    Takes in pdf path and returns the df of the table(s) and markdown of the whole pdf file.
    '''
    document = converter.convert(pdf_path).document

    dfs = [table.export_to_dataframe(doc=document) for table in document.tables]        # extracting all tables into dataframes
    df = dfs[0].copy() if dfs else None
    if df is not None:                                                              # concatenating if more than one tables 
        for next_df in dfs[1:]:                                                     
            if len(next_df.columns)==len(df.columns):
                next_df.columns = df.columns
                df = pd.concat([df,next_df],reset_index=True)

    markdown = document.export_to_markdown()
    return df,markdown