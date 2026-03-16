#!/usr/bin/env python
import os
import glob
import hashlib
from datetime import datetime

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Dossier contenant tous les CSV journaliers
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))

# Fichier qui liste les fichiers déjà traités
PROCESSED_LOG = os.environ.get(
    "PROCESSED_LOG", os.path.join(BASE_DIR, "etl", "processed_files.txt")
)


def load_processed_files():
    if not os.path.exists(PROCESSED_LOG):
        return set()
    with open(PROCESSED_LOG, "r", encoding="utf-8") as f:
        return set(line.strip() for line in f if line.strip())


def save_processed_file(filename: str):
    os.makedirs(os.path.dirname(PROCESSED_LOG), exist_ok=True)
    with open(PROCESSED_LOG, "a", encoding="utf-8") as f:
        f.write(filename + "\n")


def md5_str(value: str) -> str:
    return hashlib.md5(value.encode("utf-8")).hexdigest()


def get_connection():
    config = {
        "host": os.environ.get("DB_HOST", "localhost"),
        "port": int(os.environ.get("DB_PORT", "5432")),
        "dbname": os.environ.get("DB_NAME", "mydatabase"),
        "user": os.environ.get("DB_USER", "sylla"),
        "password": os.environ.get("DB_PASSWORD", "sylla"),
    }
    return psycopg2.connect(**config)


def insert_df(conn, df: pd.DataFrame, table_name: str):
    if df.empty:
        return
    df.columns = [c.lower() for c in df.columns]
    cols = list(df.columns)
    col_names = ",".join(f'"{c}"' for c in cols)
    values = [tuple(row) for row in df.to_numpy()]
    query = f"INSERT INTO {table_name} ({col_names}) VALUES %s ON CONFLICT DO NOTHING"
    with conn.cursor() as cur:
        execute_values(cur, query, values)


def find_csv_for_date(date_str: str) -> str:
    """
    date_str: 'YYYYMMDD'
    Recherche un fichier CSV qui contient 'YYYY-MM-DD' dans son nom.
    """
    if len(date_str) != 8 or not date_str.isdigit():
        raise ValueError("La date doit être au format YYYYMMDD.")

    formatted = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"  # YYYY-MM-DD
    pattern = os.path.join(DATA_DIR, f"*{formatted}*.csv")
    matches = glob.glob(pattern)
    if not matches:
        raise FileNotFoundError(f"Aucun fichier CSV trouvé pour la date {date_str}.")
    # on prend le premier trouvé
    return matches[0]


def process_csv(file_path: str):
    filename = os.path.basename(file_path)
    print(f"Traitement du fichier: {filename}")

    df = pd.read_csv(file_path)
    df.columns = [c.strip().lower() for c in df.columns]

    now = datetime.utcnow()

    # Raccourcis sur les colonnes attendues
    # On suppose que les colonnes existent dans le CSV, comme dans ton dataset.

    # ========================
    # Calcul des HashKeys Hubs
    # ========================
    df["customer_hk"] = df["customerid"].astype(str).apply(md5_str)
    df["employee_hk"] = df["employeeid"].astype(str).apply(md5_str)
    df["invoice_hk"] = df["invoiceid"].astype(str).apply(md5_str)
    df["invoiceline_hk"] = df["invoicelineid"].astype(str).apply(md5_str)
    df["track_hk"] = df["trackid"].astype(str).apply(md5_str)

    # ========================
    # DataFrames Hubs
    # ========================
    hub_customer = (
        df[["customer_hk", "customerid"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(columns={"customer_hk": "Customer_HK", "customerid": "CustomerId"})
    )

    hub_employee = (
        df[["employee_hk", "employeeid"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(columns={"employee_hk": "Employee_HK", "employeeid": "EmployeeId"})
    )

    # Ajouter les managers (employeereportsto) dans hub_employee
    # pour satisfaire la contrainte FK sur link_employee_reports_to
    if "employeereportsto" in df.columns:
        mgr = df[["employeereportsto"]].dropna().drop_duplicates().copy()
        mgr["Employee_HK"] = mgr["employeereportsto"].astype(int).astype(str).apply(md5_str)
        mgr = mgr.rename(columns={"employeereportsto": "EmployeeId"})
        mgr["EmployeeId"] = mgr["EmployeeId"].astype(int)
        mgr = mgr.assign(LoadDate=now, Source=filename)[["Employee_HK", "EmployeeId", "LoadDate", "Source"]]
        hub_employee = pd.concat([hub_employee, mgr]).drop_duplicates(subset=["Employee_HK"])

    hub_invoice = (
        df[["invoice_hk", "invoiceid"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(columns={"invoice_hk": "Invoice_HK", "invoiceid": "InvoiceId"})
    )

    hub_invoice_line = (
        df[["invoiceline_hk", "invoicelineid"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(
            columns={
                "invoiceline_hk": "InvoiceLine_HK",
                "invoicelineid": "InvoiceLineId",
            }
        )
    )

    hub_track = (
        df[["track_hk", "trackid"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(columns={"track_hk": "Track_HK", "trackid": "TrackId"})
    )

    # ========================
    # DataFrames Links
    # ========================

    # link_invoice_customer: Invoice_HK + Customer_HK
    lic = df[["invoice_hk", "customer_hk"]].drop_duplicates()
    lic["LinkInvoiceCustomer_HK"] = (
        lic["invoice_hk"].astype(str) + lic["customer_hk"].astype(str)
    ).apply(md5_str)
    link_invoice_customer = lic.assign(
        LoadDate=now,
        Source=filename,
    ).rename(
        columns={
            "invoice_hk": "Invoice_HK",
            "customer_hk": "Customer_HK",
        }
    )[
        ["LinkInvoiceCustomer_HK", "Invoice_HK", "Customer_HK", "LoadDate", "Source"]
    ]

    # link_invoice_line_invoice: InvoiceLine_HK + Invoice_HK
    ili = df[["invoiceline_hk", "invoice_hk"]].drop_duplicates()
    ili["LinkInvoiceLineInvoice_HK"] = (
        ili["invoiceline_hk"].astype(str) + ili["invoice_hk"].astype(str)
    ).apply(md5_str)
    link_invoice_line_invoice = ili.assign(
        LoadDate=now,
        Source=filename,
    ).rename(
        columns={
            "invoiceline_hk": "InvoiceLine_HK",
            "invoice_hk": "Invoice_HK",
        }
    )[
        [
            "LinkInvoiceLineInvoice_HK",
            "InvoiceLine_HK",
            "Invoice_HK",
            "LoadDate",
            "Source",
        ]
    ]

    # link_invoice_line_track: InvoiceLine_HK + Track_HK
    ilt = df[["invoiceline_hk", "track_hk"]].drop_duplicates()
    ilt["LinkInvoiceLineTrack_HK"] = (
        ilt["invoiceline_hk"].astype(str) + ilt["track_hk"].astype(str)
    ).apply(md5_str)
    link_invoice_line_track = ilt.assign(
        LoadDate=now,
        Source=filename,
    ).rename(
        columns={
            "invoiceline_hk": "InvoiceLine_HK",
            "track_hk": "Track_HK",
        }
    )[
        [
            "LinkInvoiceLineTrack_HK",
            "InvoiceLine_HK",
            "Track_HK",
            "LoadDate",
            "Source",
        ]
    ]

    # link_customer_employee: Customer_HK + Employee_HK
    lce = df[["customer_hk", "employee_hk"]].drop_duplicates()
    lce["LinkCustomerEmployee_HK"] = (
        lce["customer_hk"].astype(str) + lce["employee_hk"].astype(str)
    ).apply(md5_str)
    link_customer_employee = lce.assign(
        LoadDate=now,
        Source=filename,
    ).rename(
        columns={
            "customer_hk": "Customer_HK",
            "employee_hk": "Employee_HK",
        }
    )[
        [
            "LinkCustomerEmployee_HK",
            "Customer_HK",
            "Employee_HK",
            "LoadDate",
            "Source",
        ]
    ]

    # link_employee_reports_to: Employee_HK + Manager_HK (employeereportsto)
    if "employeereportsto" in df.columns:
        ler = df[["employee_hk", "employeereportsto"]].dropna().copy()
        # on suppose que employeereportsto est un EmployeeId
        ler["manager_hk"] = ler["employeereportsto"].astype(int).astype(str).apply(
            md5_str
        )
        ler = ler[["employee_hk", "manager_hk"]].drop_duplicates()
        ler["LinkEmployeeReportsTo_HK"] = (
            ler["employee_hk"].astype(str) + ler["manager_hk"].astype(str)
        ).apply(md5_str)
        link_employee_reports_to = ler.assign(
            LoadDate=now,
            Source=filename,
        ).rename(
            columns={
                "employee_hk": "Employee_HK",
                "manager_hk": "Manager_HK",
            }
        )[
            [
                "LinkEmployeeReportsTo_HK",
                "Employee_HK",
                "Manager_HK",
                "LoadDate",
                "Source",
            ]
        ]
    else:
        link_employee_reports_to = pd.DataFrame(
            columns=[
                "LinkEmployeeReportsTo_HK",
                "Employee_HK",
                "Manager_HK",
                "LoadDate",
                "Source",
            ]
        )

    # ========================
    # Satellites
    # ========================

    sat_customer = (
        df[
            [
                "customer_hk",
                "customerfirstname",
                "customerlastname",
                "customercompany",
                "customeraddress",
                "customercity",
                "customerstate",
                "customercountry",
                "customerphone",
                "customeremail",
            ]
        ]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(
            columns={
                "customer_hk": "Customer_HK",
                "customerfirstname": "CustomerFirstName",
                "customerlastname": "CustomerLastName",
                "customercompany": "CustomerCompany",
                "customeraddress": "CustomerAddress",
                "customercity": "CustomerCity",
                "customerstate": "CustomerState",
                "customercountry": "CustomerCountry",
                "customerphone": "CustomerPhone",
                "customeremail": "CustomerEmail",
            }
        )
    )

    sat_employee = (
        df[
            [
                "employee_hk",
                "employeefirstname",
                "employeelastname",
                "employeebirthdate",
                "employeehiredate",
                "employeetitle",
                "employeeaddress",
                "employeecity",
                "employeestate",
                "employeecountry",
                "employeephone",
                "employeefax",
                "employeeemail",
            ]
        ]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(
            columns={
                "employee_hk": "Employee_HK",
                "employeefirstname": "EmployeeFirstName",
                "employeelastname": "EmployeeLastName",
                "employeebirthdate": "EmployeeBirthDate",
                "employeehiredate": "EmployeeHireDate",
                "employeetitle": "EmployeeTitle",
                "employeeaddress": "EmployeeAddress",
                "employeecity": "EmployeeCity",
                "employeestate": "EmployeeState",
                "employeecountry": "EmployeeCountry",
                "employeephone": "EmployeePhone",
                "employeefax": "EmployeeFax",
                "employeeemail": "EmployeeEmail",
            }
        )
    )

    sat_invoice = (
        df[
            [
                "invoice_hk",
                "invoicedate",
                "billingaddress",
                "billingcity",
                "billingcountry",
                "billingpostalcode",
                "billingstate",
            ]
        ]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(
            columns={
                "invoice_hk": "Invoice_HK",
                "invoicedate": "InvoiceDate",
                "billingaddress": "BillingAddress",
                "billingcity": "BillingCity",
                "billingcountry": "BillingCountry",
                "billingpostalcode": "BillingPostalCode",
                "billingstate": "BillingState",
            }
        )
    )

    sat_invoice_line = (
        df[["invoiceline_hk", "unitprice", "quantity"]]
        .drop_duplicates()
        .assign(LoadDate=now, Source=filename)
        .rename(
            columns={
                "invoiceline_hk": "InvoiceLine_HK",
                "unitprice": "UnitPrice",
                "quantity": "Quantity",
            }
        )
    )

    # ========================
    # Insertion en base
    # ========================

    conn = get_connection()
    try:
        # Hubs
        insert_df(conn, hub_customer, "hub_customer")
        insert_df(conn, hub_employee, "hub_employee")
        insert_df(conn, hub_invoice, "hub_invoice")
        insert_df(conn, hub_invoice_line, "hub_invoice_line")
        insert_df(conn, hub_track, "hub_track")

        # Links
        insert_df(conn, link_invoice_customer, "link_invoice_customer")
        insert_df(conn, link_invoice_line_invoice, "link_invoice_line_invoice")
        insert_df(conn, link_invoice_line_track, "link_invoice_line_track")
        insert_df(conn, link_customer_employee, "link_customer_employee")
        insert_df(conn, link_employee_reports_to, "link_employee_reports_to")

        # Satellites
        insert_df(conn, sat_customer, "sat_customer")
        insert_df(conn, sat_employee, "sat_employee")
        insert_df(conn, sat_invoice, "sat_invoice")
        insert_df(conn, sat_invoice_line, "sat_invoice_line")

        conn.commit()
        print("Données insérées avec succès.")
    except Exception as e:
        conn.rollback()
        raise
    finally:
        conn.close()


def run_for_date(date_str: str):
    """
    Point d'entrée pour traiter UN fichier correspondant à une date donnée (YYYYMMDD).
    Utilisé pour exécutions ciblées (test, besoin spécifique).
    """
    processed = load_processed_files()
    csv_path = find_csv_for_date(date_str)
    filename = os.path.basename(csv_path)

    if filename in processed:
        print(f"Fichier déjà traité : {filename}")
        return

    process_csv(csv_path)
    save_processed_file(filename)
    print(f"Fichier marqué comme traité : {filename}")


def run_next_unprocessed_file():
    """
    Parcourt le dossier data et traite le PROCHAIN fichier CSV
    qui n'apparaît pas encore dans processed_files.txt.
    Retourne True s'il reste des fichiers à traiter, False sinon.
    """
    processed = load_processed_files()
    pattern = os.path.join(DATA_DIR, "*.csv")
    all_files = sorted(glob.glob(pattern))

    unprocessed = [
        f for f in all_files if os.path.basename(f) not in processed
    ]

    if not unprocessed:
        print("Aucun nouveau fichier CSV à traiter.")
        return False

    csv_path = unprocessed[0]
    filename = os.path.basename(csv_path)
    print(f"Prochain fichier non traité trouvé : {filename}")
    process_csv(csv_path)
    save_processed_file(filename)
    print(f"Fichier marqué comme traité : {filename}")

    remaining = len(unprocessed) - 1
    print(f"Fichiers restants à traiter : {remaining}")
    return remaining > 0


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2:
        # Mode ciblé : traiter un fichier pour une date donnée
        run_for_date(sys.argv[1])
    else:
        # Mode par défaut : traiter le prochain fichier non encore traité
        run_next_unprocessed_file()

