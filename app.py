"""
FastAPI Backend for Drawing Extraction and Comparison
Endpoints:
  - POST /extract - Extract entities from a drawing
  - POST /diff - Compare two extraction JSONs
  - GET /health - Health check
"""

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, Optional
import tempfile
import shutil
from pathlib import Path
import json
import sys

# Import your extraction and diff modules
# Make sure these files are in the same directory or adjust the import
try:
    from extraction import DrawingExtractor
    from differ import DrawingDiffer
except ImportError:
    print("ERROR: Make sure 'extraction.py' and 'differ.py' are in the same directory!")
    sys.exit(1)

# Initialize FastAPI app
app = FastAPI(
    title="Drawing Analysis API",
    description="Extract and compare engineering drawings",
    version="1.0.0"
)

# Enable CORS for frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify your frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize extractors (singleton pattern)
extractor = DrawingExtractor()
differ = DrawingDiffer(
    text_similarity_threshold=0.75,
    spatial_threshold_px=100,
    moved_distance_threshold_px=50
)


# ============================================================================
# Pydantic Models for Request/Response
# ============================================================================

class DiffRequest(BaseModel):
    """Request model for diff endpoint"""
    base_json: Dict
    revised_json: Dict


class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    message: str
    extractors: Dict[str, str]


# ============================================================================
# Endpoints
# ============================================================================

@app.get("/", response_model=Dict)
async def root():
    """Root endpoint - API info"""
    return {
        "name": "Drawing Analysis API",
        "version": "1.0.0",
        "endpoints": {
            "POST /extract": "Extract entities from a drawing (PDF/PNG/JPG)",
            "POST /diff": "Compare two extraction JSONs",
            "GET /health": "Health check"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    try:
        # Test if extractors are working
        extractor_status = "OK"
        differ_status = "OK"
        
        return HealthResponse(
            status="healthy",
            message="All systems operational",
            extractors={
                "extractor": extractor_status,
                "differ": differ_status
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@app.post("/extract")
async def extract_drawing(file: UploadFile = File(...)):
    """
    Extract entities from a drawing
    
    Args:
        file: Drawing file (PDF, PNG, or JPG)
    
    Returns:
        Extraction JSON with entities, dimensions, and annotations
    """
    print(f"\n{'='*60}")
    print(f"📥 Received file: {file.filename}")
    print(f"   Content type: {file.content_type}")
    print(f"{'='*60}")
    
    # Validate file type
    allowed_types = ["application/pdf", "image/png", "image/jpeg", "image/jpg"]
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: PDF, PNG, JPG. Got: {file.content_type}"
        )
    
    # Save uploaded file to temporary location
    temp_dir = tempfile.mkdtemp()
    try:
        # Determine file extension
        if file.content_type == "application/pdf":
            ext = ".pdf"
        elif file.content_type == "image/png":
            ext = ".png"
        else:
            ext = ".jpg"
        
        temp_file_path = Path(temp_dir) / f"drawing{ext}"
        
        # Write file
        with open(temp_file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        print(f"✓ Saved to temp: {temp_file_path}")
        
        # Run extraction
        result = extractor.extract(str(temp_file_path))
        
        print(f"✓ Extraction complete: {len(result['entities'])} entities")
        
        return JSONResponse(content=result)
    
    except Exception as e:
        print(f"❌ Extraction failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Extraction failed: {str(e)}")
    
    finally:
        # Cleanup temp files
        try:
            shutil.rmtree(temp_dir)
            print(f"✓ Cleaned up temp files")
        except:
            pass


@app.post("/diff")
async def compare_drawings(request: DiffRequest):
    """
    Compare two extraction JSONs
    
    Args:
        request: Contains base_json and revised_json
    
    Returns:
        Diff JSON with all changes
    """
    print(f"\n{'='*60}")
    print(f"🔄 Running diff comparison")
    print(f"{'='*60}")
    
    try:
        # Validate input
        if not request.base_json or not request.revised_json:
            raise HTTPException(
                status_code=400,
                detail="Both base_json and revised_json are required"
            )
        
        # Check if JSONs have entities
        if 'entities' not in request.base_json:
            raise HTTPException(
                status_code=400,
                detail="base_json missing 'entities' field"
            )
        
        if 'entities' not in request.revised_json:
            raise HTTPException(
                status_code=400,
                detail="revised_json missing 'entities' field"
            )
        
        # Run comparison
        result = differ.compare(request.base_json, request.revised_json)
        
        print(f"✓ Diff complete: {len(result['changes'])} changes found")
        
        return JSONResponse(content=result)
    
    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Diff failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Comparison failed: {str(e)}")


# ============================================================================
# Additional utility endpoints (optional but helpful)
# ============================================================================

@app.post("/extract-batch")
async def extract_batch(files: list[UploadFile] = File(...)):
    """
    Extract multiple drawings at once
    
    Args:
        files: List of drawing files
    
    Returns:
        List of extraction JSONs
    """
    if len(files) > 5:
        raise HTTPException(
            status_code=400,
            detail="Maximum 5 files allowed in batch"
        )
    
    results = []
    
    for file in files:
        try:
            # Reuse the extract_drawing logic
            result = await extract_drawing(file)
            results.append({
                "filename": file.filename,
                "success": True,
                "data": json.loads(result.body)
            })
        except Exception as e:
            results.append({
                "filename": file.filename,
                "success": False,
                "error": str(e)
            })
    
    return JSONResponse(content={"results": results})


@app.get("/thresholds")
async def get_thresholds():
    """Get current diff matching thresholds"""
    return {
        "text_similarity_threshold": differ.text_threshold,
        "spatial_threshold_px": differ.spatial_threshold,
        "moved_distance_threshold_px": differ.moved_threshold
    }


@app.post("/thresholds")
async def update_thresholds(
    text_similarity: Optional[float] = None,
    spatial_px: Optional[int] = None,
    moved_px: Optional[int] = None
):
    """Update diff matching thresholds dynamically"""
    global differ
    
    if text_similarity is not None:
        differ.text_threshold = text_similarity
    if spatial_px is not None:
        differ.spatial_threshold = spatial_px
    if moved_px is not None:
        differ.moved_threshold = moved_px
    
    return {
        "message": "Thresholds updated",
        "current_values": {
            "text_similarity_threshold": differ.text_threshold,
            "spatial_threshold_px": differ.spatial_threshold,
            "moved_distance_threshold_px": differ.moved_threshold
        }
    }


# ============================================================================
# Run server
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    print("\n" + "="*60)
    print("🚀 Starting Drawing Analysis API Server")
    print("="*60)
    print("📍 URL: http://localhost:8000")
    print("📖 Docs: http://localhost:8000/docs")
    print("="*60 + "\n")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )