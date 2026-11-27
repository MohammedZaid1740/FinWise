
import csv
import io
import tempfile

from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.database import initialize_db
from app.agents.analyst_agent import generate_financial_report
from app.services.transaction_service import import_transactions


app = FastAPI(
    title="FinWise - Personal Finance Agent",
    description="Multi-agent AI financial analysis system",
    version="1.0.0"
)


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"

MAX_FILE_SIZE = 5 * 1024 * 1024


@app.on_event("startup")
def startup():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    initialize_db()


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/test")
def test():
    return {"status": "working"}


@app.get("/api/analyze")
def analyze():
    return generate_financial_report()


@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):

    temporary_path = None

    try:

        # STEP 1: Validate the uploaded filename.

        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400,
                detail="Please upload a CSV file."
            )

        # STEP 2: Read the file and check its size.

        data = await file.read(MAX_FILE_SIZE + 1)

        if not data:
            raise HTTPException(
                status_code=400,
                detail="The uploaded CSV file is empty."
            )

        if len(data) > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=400,
                detail="File is too large. Maximum size is 5 MB."
            )

        # STEP 3: Decode the CSV file.

        text = data.decode("utf-8-sig")

        # STEP 4: Validate required CSV columns.

        reader = csv.DictReader(io.StringIO(text))

        required_columns = {
            "date",
            "description",
            "amount",
            "type"
        }

        actual_columns = {
            name.strip().lower()
            for name in (reader.fieldnames or [])
            if name
        }

        if not required_columns.issubset(actual_columns):
            raise HTTPException(
                status_code=400,
                detail="CSV must contain: date, description, amount, type."
            )

        # STEP 5: Create a unique temporary CSV file.

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            suffix=".csv",
            prefix="finwise_upload_",
            dir=DATA_DIR,
            delete=False
        ) as temporary_file:

            temporary_file.write(text)
            temporary_path = Path(temporary_file.name)

        # STEP 6: Import transactions into the database.

        imported_count = import_transactions(temporary_path)

        return {
            "message": "CSV uploaded successfully.",
            "imported_transactions": imported_count,
            "note": "Duplicate transactions are automatically ignored."
        }

    except HTTPException:
        raise

    except UnicodeDecodeError:
        raise HTTPException(
            status_code=400,
            detail="Unable to read file. Please use UTF-8 CSV encoding."
        )

    except (ValueError, csv.Error) as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    finally:

        # STEP 7: Always clean up the temporary file.

        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

        await file.close()
