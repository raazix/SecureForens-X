class Signatures:
    # JPEG
    JPEG_START = b'\xFF\xD8\xFF'
    JPEG_END = b'\xFF\xD9'
    
    # PNG
    PNG_START = b'\x89\x50\x4E\x47\x0D\x0A\x1A\x0A'
    PNG_END = b'IEND'
    
    # PDF
    PDF_START = b'%PDF-'
    PDF_END = b'%%EOF'
    
    # ZIP variants
    ZIP_START_1 = b'\x50\x4B\x03\x04'
    ZIP_START_2 = b'\x50\x4B\x05\x06'
    ZIP_START_3 = b'\x50\x4B\x07\x08'
    
    # DOCX and XLSX identifiers (within uncompressed ZIP metadata)
    DOCX_MARKER = b'word/'
    XLSX_MARKER = b'xl/'
    CONTENT_TYPES_MARKER = b'[Content_Types].xml'

    # Mapping
    FORMAT_MAPPING = {
        JPEG_START: "JPEG",
        PNG_START: "PNG",
        PDF_START: "PDF",
        ZIP_START_1: "ZIP",
        ZIP_START_2: "ZIP",
        ZIP_START_3: "ZIP"
    }
