import os
import base64
import tempfile
import logging
from flask import Flask, request, render_template_string, send_file
from jinja2 import Template
from weasyprint import HTML
from datetime import datetime, timedelta
import random
import pandas as pd

# Configure logging for debugging
logging.basicConfig(level=logging.DEBUG)

app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "fallback-secret-key-for-development")

# -------------------- Shared Receipt Template --------------------
receipt_template = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Uber Receipt</title>
<style>
    body { font-family: Arial, sans-serif; margin: 40px; color: #000; }
    .uber-logo { font-size: 40px; font-weight: bold; }
    .top-right { float: right; text-align: right; font-size: 14px; margin-top: -40px; }
    h2 { margin-top: 50px; }
    .total { display: flex; justify-content: space-between; align-items: center; margin: 30px 0; }
    .fare-breakdown { font-size: 14px; margin-top: 10px; }
    .cash-icon { width: 25px; height: auto; vertical-align: middle; margin-right: 10px; }
    .pool { background-color: #000; color: #fff; display: inline-block; padding: 4px 8px; font-size: 14px; margin-top: 20px; }
    .trip-info { margin-top: 20px; font-size: 14px; }
    .trip-info p { margin: 5px 0; }
    .gray { color: gray; }
    .cash-line { display: flex; align-items: center; justify-content: space-between; margin-top: 5px; }
    .page-break { page-break-after: always; }
</style>
</head>
<body>
<div class="container">
    <div class="uber-logo">Uber</div>
    <div class="top-right">
        <div>Total: ₹{{ Amount }}</div>
        <div>{{ DateStr }}</div>
    </div>
    <h2>Thanks for riding, {{ username }}</h2>
    <p>We hope you enjoyed your ride this {{ 'morning' if Start_Time.startswith('07') else 'evening' }}.</p>

    <div class="total">
        <div><strong>Total</strong></div>
        <div><strong>₹{{ Amount }}</strong></div>
    </div>

    <div class="fare-breakdown">
        <div>Trip fare <span style="float:right;">₹{{ Amount }}</span></div><br>
        <div>Subtotal <span style="float:right;">₹{{ Amount }}</span></div><br><br>
        <div style="margin-top: 10px;">Amount Charged</div><br>
        <div class="cash-line">
            <div>
                <img src="{{ image_path }}" class="cash-icon" alt="Cash Icon">
                Paid in cash
            </div>
            <div>₹{{ Amount }}</div>
        </div>
    </div>
    <br>

    <div class="pool">POOL</div> <span class="gray">{{ KM }} km | {{ TimeTaken }} min</span>

    <div class="trip-info">
        <p><strong>{{ Start_Time }}</strong><br>{{ Pickup_Address }}</p>
        <br><br>
        <p><strong>{{ End_Time }}</strong><br>{{ Drop_Address }}</p>
    </div>
</div>
<div class="page-break"></div>
</body>
</html>
"""

ADDRESSES = [
    ("Tapovan", "Krishnadhama Tapovana, Near Dhindoshi Metro Station A-1, Malad East Mumbai, Maharashtra 400097"),
    ("Malad Foot Over Bridge", "Malad Footover Bridge, Malad Railway Station, Vijaykarwadi, Malad West Mumbai Maharashtra 400064"),
    ("Nayandahalli", "Nayandahalli Railway station, ITI Layout, Dr. Ambedkar Nagar, NayandaHalli, Bengaluru 560039."),
    ("Banglore Airport", "Nadaprabhu Kempegowda International Airport, BIAL Road, Devenhalli, Bengaluru, Karnataka, 560300."),
    ("Mumbai Airport", "Terminal 1, Navpada, Vile Parle East, Vile Parle, Mumbai, Maharashtra 400099.")
]

# -------------------- Landing Page --------------------
@app.route("/")
def home():
    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en" data-bs-theme="dark">
    <head>
        <title>Receipt Generator</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
        <style>
            body {
                display: flex;
                justify-content: center;
                align-items: center;
                height: 100vh;
                flex-direction: column;
            }
            h1 {
                margin-bottom: 3rem;
                font-weight: 700;
            }
            .btn-lg {
                width: 280px;
                font-weight: 600;
                margin: 0.5rem;
            }
            .btn-container {
                display: flex;
                gap: 2rem;
                flex-wrap: wrap;
                justify-content: center;
            }
        </style>
    </head>
    <body>
        <div class="container text-center">
            <h1>Receipt Generator</h1>
            <div class="btn-container">
                <a href="/manual" class="btn btn-outline-primary btn-lg">
                    <i data-feather="edit-3"></i> Manual Receipt Generator
                </a>
                <a href="/excel" class="btn btn-outline-success btn-lg">
                    <i data-feather="upload"></i> Excel Receipt Generator
                </a>
            </div>
        </div>
        <script src="https://unpkg.com/feather-icons"></script>
        <script>feather.replace()</script>
    </body>
    </html>
    """)

# -------------------- Manual Receipt Generator --------------------
@app.route("/manual", methods=["GET", "POST"])
def manual():
    if request.method == "POST":
        form = request.form
        username = form.get("username", "").strip()
        date = form.get("date", "").strip()
        pickup_input = form.get("from", "").strip()
        drop_input = form.get("to", "").strip()
        km = form.get("km", "").strip()
        amount = form.get("amount", "").strip()
        start_time = form.get("start_time", "").strip()
        end_time = form.get("end_time", "").strip()

        if not all([username, date, pickup_input, drop_input, km, amount, start_time, end_time]):
            return "All fields are mandatory", 400

        try:
            date_obj = datetime.strptime(date, "%Y-%m-%d")
            date_str = date_obj.strftime("%a, %B %d, %Y")
        except:
            return "Invalid date format", 400

        try:
            start_dt = datetime.strptime(start_time, "%H:%M")
            end_dt = datetime.strptime(end_time, "%H:%M")
            if end_dt < start_dt:
                end_dt += timedelta(days=1)
            duration = int((end_dt - start_dt).total_seconds() // 60)
        except:
            return "Invalid time format", 400

        pickup_address = dict(ADDRESSES).get(pickup_input, pickup_input)
        drop_address = dict(ADDRESSES).get(drop_input, drop_input)

        # Swap pickup/drop if after 12:00 noon
        if start_dt.hour < 12:
            trip_pickup = pickup_address
            trip_drop = drop_address
        else:
            trip_pickup = drop_address
            trip_drop = pickup_address

        # Load PNG icon and convert to data URI
        image_path = os.path.abspath("money.png")
        if not os.path.exists(image_path):
            return "money.png not found in current directory", 500
        
        with open(image_path, "rb") as img_file:
            image_base64 = base64.b64encode(img_file.read()).decode("utf-8")
            image_data_uri = f"data:image/png;base64,{image_base64}"

        template = Template(receipt_template)
        html = template.render(
            username=username,
            DateStr=date_str,
            Pickup_Address=trip_pickup,
            Drop_Address=trip_drop,
            KM=km,
            Amount=amount,
            Start_Time=start_time,
            End_Time=end_time,
            TimeTaken=str(duration),
            image_path=image_data_uri
        )

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            HTML(string=html).write_pdf(tmp.name)
            return send_file(tmp.name, as_attachment=True, download_name=f"receipt_{date}.pdf")

    options = ''.join([f'<option value="{name}">{name}</option>' for name, _ in ADDRESSES])
    return render_template_string(f"""
    <!DOCTYPE html>
    <html lang="en" data-bs-theme="dark">
    <head>
        <title>Manual Trip Entry</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container">
            <div class="row justify-content-center">
                <div class="col-lg-8">
                    <div class="card mt-4">
                        <div class="card-body">
                            <h2 class="card-title text-center mb-4">
                                <i data-feather="edit-3"></i> Enter Trip Details
                            </h2>
                          
                            <form method="post" class="row g-3">
                                <div class="col-md-6">
                                    <label for="username" class="form-label">Name</label>
                                    <input type="text" id="username" name="username" class="form-control" required>
                                </div>
                                <div class="col-md-6">
                                    <label for="date" class="form-label">Date</label>
                                    <input type="date" id="date" name="date" class="form-control" required>
                                </div>

                                <div class="col-md-6">
                                    <label for="from" class="form-label">From (Pickup)</label>
                                    <select id="from" name="from" class="form-select" required>{options}</select>
                                </div>
                                <div class="col-md-6">
                                    <label for="to" class="form-label">To (Drop)</label>
                                    <select id="to" name="to" class="form-select" required>{options}</select>
                                </div>

                                <div class="col-md-3">
                                    <label for="km" class="form-label">KM</label>
                                    <input type="number" step="0.1" id="km" name="km" class="form-control" required>
                                </div>
                                <div class="col-md-3">
                                    <label for="amount" class="form-label">Amount (₹)</label>
                                    <input type="number" step="0.01" id="amount" name="amount" class="form-control" required>
                                </div>
                                <div class="col-md-3">
                                    <label for="start_time" class="form-label">Start Time</label>
                                    <input type="time" id="start_time" name="start_time" class="form-control" required>
                                </div>
                                <div class="col-md-3">
                                    <label for="end_time" class="form-label">End Time</label>
                                    <input type="time" id="end_time" name="end_time" class="form-control" required>
                                </div>

                                <div class="col-12 text-center mt-4">
                                    <button type="submit" class="btn btn-primary btn-lg">
                                        <i data-feather="download"></i> Generate PDF
                                    </button>
                                </div>
                            </form>
                            
                            <div class="alert alert-info mt-4">
                                <small>
                                    <i data-feather="info"></i>
                                    Trips starting before 12:00 are treated as Morning; after 12:00 as Evening (pickup/drop swapped accordingly).
                                </small>
                            </div>
                            
                            <div class="text-center mt-3">
                                <a href="/" class="btn btn-outline-secondary">
                                    <i data-feather="arrow-left"></i> Back to Home
                                </a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        <script src="https://unpkg.com/feather-icons"></script>
        <script>feather.replace()</script>
    </body>
    </html>
    """)

# -------------------- Excel Receipt Generator --------------------
def match_column(df_columns, keywords):
    """Match column names with keywords for Excel processing"""
    for col in df_columns:
        col_clean = col.strip().lower()
        if any(k in col_clean for k in keywords):
            return col
    return None

def parse_time_cell(cell):
    """Parse time from Excel cell"""
    if isinstance(cell, datetime):
        return cell
    cell = str(cell).strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(cell, fmt)
        except:
            continue
    return None

@app.route("/excel", methods=["GET", "POST"])
def excel():
    if request.method == "POST":
        username = request.form.get("username", "User")
        file = request.files.get("file")
        if not file:
            return "No file uploaded", 400

        try:
            df = pd.read_excel(file)
            df.columns = [col.strip() for col in df.columns]

            # Map columns
            col_date = match_column(df.columns, ["date"])
            col_from = match_column(df.columns, ["from"])
            col_to = match_column(df.columns, ["to"])
            col_kms = match_column(df.columns, ["km"])
            col_amount = match_column(df.columns, ["amount"])
            col_start_time = match_column(df.columns, ["start"])
            col_end_time = match_column(df.columns, ["end"])

            required = {
                "Date": col_date,
                "From": col_from,
                "To": col_to,
                "KM": col_kms,
                "Amount": col_amount,
                "Start Time": col_start_time,
                "End Time": col_end_time
            }

            missing = [k for k, v in required.items() if v is None]
            if missing:
                return f"Missing columns: {', '.join(missing)}", 400

            # Load PNG icon
            image_path = os.path.abspath("money.png")
            if not os.path.exists(image_path):
                return "money.png not found in current directory", 500
            
            with open(image_path, "rb") as img_file:
                image_base64 = base64.b64encode(img_file.read()).decode("utf-8")
                image_data_uri = f"data:image/png;base64,{image_base64}"

            # Generate combined PDF
            all_html = ""
            template = Template(receipt_template)

            for _, row in df.iterrows():
                try:
                    # Parse date
                    date_val = row[col_date]
                    if isinstance(date_val, datetime):
                        date_obj = date_val
                    else:
                        date_obj = datetime.strptime(str(date_val).strip(), "%Y-%m-%d")
                    date_str = date_obj.strftime("%a, %B %d, %Y")

                    # Parse times
                    start_time_val = parse_time_cell(row[col_start_time])
                    end_time_val = parse_time_cell(row[col_end_time])
                    
                    if not start_time_val or not end_time_val:
                        continue

                    start_time = start_time_val.strftime("%H:%M")
                    end_time = end_time_val.strftime("%H:%M")

                    # Calculate duration
                    if end_time_val < start_time_val:
                        end_time_val += timedelta(days=1)
                    duration = int((end_time_val - start_time_val).total_seconds() // 60)

                    # Get addresses
                    pickup_input = str(row[col_from]).strip()
                    drop_input = str(row[col_to]).strip()
                    pickup_address = dict(ADDRESSES).get(pickup_input, pickup_input)
                    drop_address = dict(ADDRESSES).get(drop_input, drop_input)

                    # Morning/Evening logic
                    if start_time_val.hour < 12:
                        trip_pickup = pickup_address
                        trip_drop = drop_address
                    else:
                        trip_pickup = drop_address
                        trip_drop = pickup_address

                    html = template.render(
                        username=username,
                        DateStr=date_str,
                        Pickup_Address=trip_pickup,
                        Drop_Address=trip_drop,
                        KM=str(row[col_kms]),
                        Amount=str(row[col_amount]),
                        Start_Time=start_time,
                        End_Time=end_time,
                        TimeTaken=str(duration),
                        image_path=image_data_uri
                    )
                    all_html += html

                except Exception as e:
                    app.logger.error(f"Error processing row: {e}")
                    continue

            if not all_html:
                return "No valid receipts generated from Excel data", 400

            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                HTML(string=all_html).write_pdf(tmp.name)
                return send_file(tmp.name, as_attachment=True, download_name="bulk_receipts.pdf")

        except Exception as e:
            app.logger.error(f"Excel processing error: {e}")
            return f"Error processing Excel file: {str(e)}", 400

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en" data-bs-theme="dark">
    <head>
        <title>Excel Receipt Generator</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
    </head>
    <body>
        <div class="container">
            <div class="row justify-content-center">
                <div class="col-lg-8">
                    <div class="card mt-4">
                        <div class="card-body">
                            <h2 class="card-title text-center mb-4">
                                <i data-feather="upload"></i> Excel Receipt Generator
                            </h2>
                            
                            <form method="post" enctype="multipart/form-data" class="mb-4">
                                <div class="mb-3">
                                    <label for="username" class="form-label">Username</label>
                                    <input type="text" id="username" name="username" class="form-control" 
                                           placeholder="Enter your name" required>
                                </div>
                                
                                <div class="mb-3">
                                    <label for="file" class="form-label">Excel File</label>
                                    <input type="file" id="file" name="file" class="form-control" 
                                           accept=".xlsx,.xls" required>
                                </div>
                                
                                <div class="text-center">
                                    <button type="submit" class="btn btn-success btn-lg">
                                        <i data-feather="upload"></i> Generate Bulk PDFs
                                    </button>
                                </div>
                            </form>
                            
                            <div class="alert alert-info">
                                <h6><i data-feather="info"></i> Required Excel Columns:</h6>
                                <ul class="mb-0">
                                    <li><strong>Date:</strong> Travel date (YYYY-MM-DD format)</li>
                                    <li><strong>From:</strong> Pickup location</li>
                                    <li><strong>To:</strong> Drop location</li>
                                    <li><strong>KM:</strong> Distance in kilometers</li>
                                    <li><strong>Amount:</strong> Trip fare</li>
                                    <li><strong>Start:</strong> Start time (HH:MM format)</li>
                                    <li><strong>End:</strong> End time (HH:MM format)</li>
                                </ul>
                            </div>
                            
                            <div class="text-center">
                                <a href="/template.xlsx" class="btn btn-outline-info me-2">
                                    <i data-feather="download"></i> Download Template
                                </a>
                                <a href="/" class="btn btn-outline-secondary">
                                    <i data-feather="arrow-left"></i> Back to Home
                                </a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        <script src="https://unpkg.com/feather-icons"></script>
        <script>feather.replace()</script>
    </body>
    </html>
    """)

@app.route("/template.xlsx")
def download_template():
    """Download Excel template"""
    return send_file("template.xlsx", as_attachment=True)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
