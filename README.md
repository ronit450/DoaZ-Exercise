# Engineering Drawing Comparison Tool

A full-stack application for extracting entities from engineering drawings and comparing changes between versions.

## Project Structure

```
doaz-exercise/
├── frontend/               # React + Vite frontend
│   ├── src/
│   │   ├── App.jsx         # Main comparison UI
│   │   ├── index.css       # Tailwind styles
│   │   └── main.jsx        # Entry point
│   ├── package.json
│   └── vite.config.js
├── app.py                  # FastAPI backend server
├── extraction.py           # Drawing entity extraction (OCR)
├── differ.py               # Diff comparison engine
├── drawing1.json           # Sample extraction data
└── drawing2.json           # Sample extraction data
```

## Requirements

### Backend (Python)

- Python 3.9+
- Tesseract OCR
- Poppler (for PDF support)

### Python Dependencies

```
fastapi
uvicorn
python-multipart
pydantic
opencv-python
numpy
pytesseract
pdf2image
Pillow
```

### Frontend (Node.js)

- Node.js 18+
- npm or yarn

## Installation

### 1. Install Tesseract OCR

**Windows:**
- Download from: https://github.com/UB-Mannheim/tesseract/wiki
- Install to `C:\Program Files\Tesseract-OCR\`
- Add to PATH

**macOS:**
```bash
brew install tesseract
```

**Linux:**
```bash
sudo apt install tesseract-ocr
```

### 2. Install Poppler (for PDF support)

**Windows:**
- Download from: https://github.com/osber/poppler-windows/releases
- Extract and add `bin` folder to PATH

**macOS:**
```bash
brew install poppler
```

**Linux:**
```bash
sudo apt install poppler-utils
```

### 3. Install Python Dependencies

```bash
pip install fastapi uvicorn python-multipart pydantic opencv-python numpy pytesseract pdf2image Pillow
```

### 4. Install Frontend Dependencies

```bash
cd frontend
npm install
```

## Running the Application

### Start Backend Server

From the root directory:

```bash
python app.py
```

The API will be available at:
- API: http://localhost:8000
- Docs: http://localhost:8000/docs

### Start Frontend Dev Server

From the `frontend` directory:

```bash
cd frontend
npm run dev
```

The frontend will be available at http://localhost:5173

## Usage

1. Open http://localhost:5173 in your browser
2. Upload **Drawing A** (base version) - PDF, PNG, or JPG
3. Click **Extract Drawing A** to extract entities
4. Upload **Drawing B** (revised version)
5. Click **Extract Drawing B** to extract entities
6. Click **Run Diff Comparison** to see changes
7. Use **Download JSON** buttons to save extraction results

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API info |
| GET | `/health` | Health check |
| POST | `/extract` | Extract entities from a drawing file |
| POST | `/diff` | Compare two extraction JSONs |
| POST | `/extract-batch` | Batch extraction (max 5 files) |
| GET | `/thresholds` | Get current diff thresholds |
| POST | `/thresholds` | Update diff thresholds |

## Supported File Types

- PDF
- PNG
- JPG/JPEG

## Features

- OCR-based text extraction from engineering drawings
- Dimension detection (diameters, radii, angles, tolerances)
- Entity comparison with similarity scoring
- Change categorization: Added, Removed, Modified, Moved
- JSON export of extraction results

## Troubleshooting

### Tesseract not found
Make sure Tesseract is installed and the path in `extraction.py` is correct:
```python
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
```

### PDF extraction fails
Ensure Poppler is installed and in your PATH.

### CORS errors
The backend allows all origins by default. For production, update `app.py`:
```python
allow_origins=["http://localhost:5173"]
```
