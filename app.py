import os
import base64
import tempfile
from flask import Flask, request, render_template_string, send_file
from jinja2 import Template
from weasyprint import HTML
from datetime import datetime, timedelta
import random
import pandas as pd

app = Flask(__name__)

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
    <html lang="en">
    <head>
        <title>Receipt Generator</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body {
                background-color: #f8f9fa;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 50vh;
                flex-direction: column;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            }
            h1 {
                margin-bottom: 3rem;
                font-weight: 700;
            }
            .btn-lg {
                width: 240px;
                font-weight: 600;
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
        <h1>Select Receipt Generator</h1>
        <div class="btn-container">
            <a href="/manual" class="btn btn-primary btn-lg shadow-sm">Manual Receipt Generator</a>
            <a href="/excel" class="btn btn-success btn-lg shadow-sm">Excel Receipt Generator</a>
        </div>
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
            return "Invalid date", 400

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
            return send_file(tmp.name, as_attachment=True, download_name=f"{date}.pdf")

    options = ''.join([f'<option value="{name}">{name}</option>' for name, _ in ADDRESSES])
    return render_template_string(f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <title>Manual Trip Entry</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body {{
                background-color: #f8f9fa;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            }}
            .container {{
                max-width: 720px;
                margin-top: 40px;
                margin-bottom: 40px;
            }}
            .card {{
                border-radius: 15px;
                box-shadow: 0 8px 20px rgb(0 0 0 / 0.1);
                padding: 30px;
            }}
            h2 {{
                font-weight: 700;
                margin-bottom: 30px;
                color: #333;
            }}
            .form-label {{
                font-weight: 600;
                color: #555;
            }}
            .btn-primary {{
                font-weight: 700;
                padding: 12px 40px;
            }}
            .note {{
                font-size: 0.85rem;
                color: #666;
                margin-top: 15px;
            }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="card bg-white">
                <h2>Enter Trip Details</h2>
              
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
    <button type="submit" class="btn btn-primary btn-lg">Generate PDF</button>
  </div>
</form>

                
                
                <p class="note text-center"><small>Trips starting before 12:00 are treated as Morning; after 12:00 as Evening (pickup/drop swapped accordingly).</small></p>
                <div class="text-center mt-3">
                    <a href="/" class="btn btn-outline-secondary">Back to Home</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """)

# -------------------- Excel Receipt Generator --------------------
def match_column(df_columns, keywords):
    for col in df_columns:
        col_clean = col.strip().lower()
        if any(k in col_clean for k in keywords):
            return col
    return None

def parse_time_cell(cell):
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

        df = pd.read_excel(file)
        df.columns = [col.strip() for col in df.columns]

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
            "Trip start time": col_start_time,
            "Trip end time": col_end_time
        }

        missing = [k for k, v in required.items() if not v]
        if missing:
            return f"Missing columns in Excel: {missing}", 400

        start_times, end_times, durations = [], [], []
        for i, row in df.iterrows():
            start_raw = row.get(col_start_time)
            end_raw = row.get(col_end_time)

            start_dt = parse_time_cell(start_raw)
            end_dt = parse_time_cell(end_raw)

            if start_dt and end_dt:
                if end_dt < start_dt:
                    end_dt += timedelta(days=1)
                duration = int((end_dt - start_dt).total_seconds() // 60)
            else:
                if i % 2 == 0:
                    start_dt = datetime.strptime(f"07:{random.randint(30, 50)}", "%H:%M")
                else:
                    start_dt = datetime.strptime(f"18:{random.randint(30, 59)}", "%H:%M")
                end_dt = start_dt + timedelta(minutes=15)
                duration = 15

            start_times.append(start_dt.strftime("%H:%M"))
            end_times.append(end_dt.strftime("%H:%M"))
            durations.append(duration)

        df["Start_Time"] = start_times
        df["End_Time"] = end_times
        df["TimeTaken"] = durations
        df["DateStr"] = pd.to_datetime(df[col_date], errors="coerce").dt.strftime('%a, %B %d, %Y')

        image_path = os.path.abspath("money.png")
        if not os.path.exists(image_path):
            return "money.png not found in current directory", 500

        with open(image_path, "rb") as img_file:
            image_base64 = base64.b64encode(img_file.read()).decode("utf-8")
            image_data_uri = f"data:image/png;base64,{image_base64}"

        template = Template(receipt_template)
        combined_html = ""
        for _, row in df.iterrows():
            html = template.render(
                username=username,
                Amount=row[col_amount],
                DateStr=row["DateStr"],
                Pickup_Address=row[col_from],
                Drop_Address=row[col_to],
                KM=row[col_kms],
                TimeTaken=row["TimeTaken"],
                Start_Time=row["Start_Time"],
                End_Time=row["End_Time"],
                image_path=image_data_uri
            )
            combined_html += html

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            HTML(string=combined_html).write_pdf(tmp.name)
            month_name = datetime.now().strftime("%B")
            return send_file(tmp.name, as_attachment=True, download_name=f"{month_name} Travel Expenses.pdf")

    return render_template_string("""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <title>Excel Receipt Generator</title>
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
        <style>
            body {
                background-color: #f8f9fa;
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            }
            .container {
                max-width: 600px;
                margin-top: 50px;
                margin-bottom: 50px;
            }
            .card {
                border-radius: 15px;
                box-shadow: 0 8px 20px rgb(0 0 0 / 0.1);
                padding: 30px;
            }
            h2 {
                font-weight: 700;
                margin-bottom: 30px;
                color: #333;
                text-align: center;
            }
            .form-label {
                font-weight: 600;
                color: #555;
            }
            .btn-success {
                font-weight: 700;
                padding: 12px 40px;
                width: 100%;
            }
            .back-link {
                text-align: center;
                margin-top: 20px;
            }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="card bg-white">
                <h2>Upload Excel for Receipt Generation</h2>
                <form method="post" enctype="multipart/form-data">
                    <div class="mb-3">
                        <label for="username" class="form-label">Your Name</label>
                        <input type="text" id="username" name="username" class="form-control" required>
                    </div>
                    <div class="mb-3">
                        <label for="file" class="form-label">Excel File (.xlsx)</label>
                        <input type="file" id="file" name="file" accept=".xlsx" class="form-control" required>
                    </div>
                    <button type="submit" class="btn btn-success">Generate PDF</button>
                    <div class="mt-4 text-center">
                        <a href="/download-template" class="btn btn-primary">Download Excel Template</a>
                    </div>
                </form>
                <div class="back-link mt-3">
                    <a href="/" class="btn btn-outline-secondary">Back to Home</a>
                </div>
            </div>
        </div>
    </body>
    </html>
    """)

# -------------------- Excel Template Download --------------------
@app.route("/download-template")
def download_template():
    template_path = os.path.join(os.path.dirname(__file__), "template.xlsx")
    if not os.path.exists(template_path):
        # Create a minimal template if missing
        df = pd.DataFrame(columns=[
            "Date", "From", "To", "KM", "Amount", "Trip start time", "Trip end time"
        ])
        df.to_excel(template_path, index=False)
    return send_file(template_path, as_attachment=True, download_name="template.xlsx")

if __name__ == "__main__":
    app.run(debug=True, port=5055)
