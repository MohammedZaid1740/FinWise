
import csv
import io
import tempfile

from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.database import initialize_db, get_connection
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
SAMPLE_CSV = DATA_DIR / "sample_transactions.csv"

MAX_FILE_SIZE = 5 * 1024 * 1024


@app.on_event("startup")
def startup():

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Initialize the database.
    initialize_db()

    # Check whether the database already contains transactions.
    connection = get_connection()

    try:
        result = connection.execute(
            "SELECT COUNT(*) FROM transactions"
        ).fetchone()

        transaction_count = result[0]

    finally:
        connection.close()

    # Import sample transactions if the database is empty.
    if transaction_count == 0 and SAMPLE_CSV.exists():

        imported_count = import_transactions(SAMPLE_CSV)

        print(
            f"FinWise initialized with {imported_count} sample transactions."
        )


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

        if not file.filename or not file.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400,
                detail="Please upload a CSV file."
            )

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

        text = data.decode("utf-8-sig")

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

        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

        await file.close()
