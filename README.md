# Shakthi Bond by SS Enterprises

Responsive business management and billing starter application.

## Features
- Inventory and stock tracking; stock decreases when a bill is created.
- Shop/customer accounts and payment receipts.
- Invoice generation with print / Save as PDF.
- Expense tracking.
- Today, this-week and this-month reports.
- CSV exports for bills and stock.
- PostgreSQL on Render for shared cloud data across devices.

## Deploy to Render
1. Upload these files to the root of your GitHub repository.
2. In Render, choose **New + → Blueprint** and connect this repository.
3. Review the resources. The Blueprint requests a web service and PostgreSQL database.
4. Set `APP_PASSWORD` to a strong password in the Render environment settings when prompted.
5. Deploy. Open the generated `onrender.com` URL on phone and laptop.

Important: Free database availability, expiry, storage and service limits can change. Check the current price and expiry shown by Render before confirming any resource. Do not enter real business records until you have tested the app and arranged regular exports/backups.

## Accounting notes
- Sales are invoice totals, not cash receipts.
- Receipts record money actually collected.
- Outstanding is calculated from total invoices less all receipts.
- Estimated net profit is sales less the cost of items sold and recorded expenses.
- This starter does not yet include GST/tax calculations, purchase invoices, supplier accounts, user roles, or a formal audit log. Confirm invoice requirements with an accountant before using it as a tax invoice.

## Local run
```bash
pip install -r requirements.txt
set APP_PASSWORD=your-own-password
python app.py
```
Open http://127.0.0.1:5000
