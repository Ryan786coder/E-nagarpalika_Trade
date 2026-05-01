from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error
from frappe.utils import format_date
from frappe.utils.pdf import get_pdf
from io import BytesIO
import openpyxl


@frappe.whitelist()
def fetch_modified_create_credit_data(page=1, page_size=20, for_create_credit =False, for_credit_delete = False, for_create_demand =False, for_demand_delete = False, for_excel=False, for_pdf=False, **filters):
    try:
        page = int(page)
        page_size = int(page_size)
        start = 0 if for_excel or for_pdf else (page - 1) * page_size
        conditions = {}
        if filters.get("ulb_city_code"):
            conditions["ulb"] = filters["ulb_city_code"]
        if filters.get("registration_number"):
            conditions["registration_no"] = ["like", f"%{filters['registration_number']}%"]
        if filters.get("from_date") and filters.get("to_date"):
            conditions["posting_date"] = ["between", [filters["from_date"], filters["to_date"]]]
            
        user_roles = frappe.get_roles(frappe.session.user)
        is_chicken_fish_hod = "Trade HOD - Chicken/Fish Vendor" in user_roles

        allowed_trade_licenses = None
        if is_chicken_fish_hod:
            allowed_trade_licenses = frappe.get_all(
                "Trade License Master",
                filters={"trade_type": "06"},
                pluck="name"
            )

            # No access → no data
            if not allowed_trade_licenses:
                return {
                    "status": "no_data",
                    "results": ([], [])
                }

        if allowed_trade_licenses:
            conditions["registration_no"] = ["in", allowed_trade_licenses]
   
        
        if filters.get("credit_modification") == "1":
            delete_credit_records = []
            create_credit_records = []
            trade_collection_conditions = conditions.copy()
            trade_collection_conditions["credit_or_collection_record"] = "Credit"
            trd_colletion_doc = frappe.get_list("Trade Collection",filters=trade_collection_conditions,
                                    fields=['name', 'iteam_frees', 'penalty', 'form_fees', 'posting_date','registration_no'])
            for trad_credit in trd_colletion_doc:
                    lic_mst_doc = frappe.get_doc("Trade License Master",trad_credit.registration_no)
                    credit_latest_records = {}
                    credit_latest_records['ulb']=lic_mst_doc.ulb_name
                    credit_latest_records['trade_id']=lic_mst_doc.name
                    credit_latest_records['trade_owner_name']=lic_mst_doc.owner_name
                    credit_latest_records['ward']=lic_mst_doc.ward_name
                    credit_latest_records['zone']=lic_mst_doc.zone_name
                    credit_latest_records['shop_add']=lic_mst_doc.houseplotbuilding_no + " " + lic_mst_doc.street + " " + lic_mst_doc.ward_name + " " + lic_mst_doc.zone_name + " " + lic_mst_doc.pincode
                    credit_latest_records['mobile_number']= lic_mst_doc.mobile
                    credit_latest_records['year']=trad_credit.posting_date.year
                    credit_latest_records['month']=trad_credit.posting_date.month
                    credit_latest_records['fees']=trad_credit.item_fees
                    credit_latest_records['pentalty']=trad_credit.penalty
                    credit_latest_records['form_fees']= trad_credit.form_fees
                    
                    create_credit_records.append(credit_latest_records)

            # Trade modified Delete Credit Data
            if "posting_date" in conditions:
                conditions["creation"] = conditions.pop("posting_date") 

            credit_delete_trade_records = frappe.get_all(
                "Trade Modify Delete Credit",
                filters=conditions,
                fields=["creation", "credit_id", "amount", "owner", "demand_type","name", "registration_no", "name"],
                order_by="creation desc",
            )

            for trade_delete in credit_delete_trade_records:

                lic_mst_doc = frappe.get_doc("Trade License Master",trade_delete.registration_no)
                delete_latest_records = {}
                delete_latest_records['ulb']=lic_mst_doc.ulb_name
                delete_latest_records['trade_id']=lic_mst_doc.name
                delete_latest_records['trade_owner_name']=lic_mst_doc.owner_name
                delete_latest_records['ward']=lic_mst_doc.ward_name
                delete_latest_records['zone']=lic_mst_doc.zone_name
                delete_latest_records['shop_add']=lic_mst_doc.houseplotbuilding_no +  " " + lic_mst_doc.street + " " + lic_mst_doc.ward_name + " " + lic_mst_doc.zone_name + " " + lic_mst_doc.pincode
                delete_latest_records['mobile_number']= lic_mst_doc.mobile
                delete_latest_records['amount']=trade_delete.amount
                delete_latest_records['credit_type']=trade_delete.demand_type
                delete_latest_records['deleted_by']=trade_delete.owner
                delete_latest_records['delete_date']=trade_delete.creation.strftime("%d-%m-%Y")
                
                delete_credit_records.append(delete_latest_records)

            if for_excel:
                if  for_create_credit:
                    return generate_excel(create_credit_records, "Modified Create Credit Report", "create_credit")
                elif for_credit_delete:
                    return generate_excel(delete_credit_records, "Modified Delete Credit Report", "delete_credit")
            if for_pdf:
                if  for_create_credit:
                    return generate_pdf(create_credit_records, filters.get("from_date"), filters.get("to_date"), "Arrear Correction Trade Report", "create_credit")
                elif for_credit_delete:
                    return generate_pdf(delete_credit_records, filters.get("from_date"), filters.get("to_date"), "Arrear Correction Report", "delete_credit")
                    
            total_results = len(create_credit_records)

            return {
                "status": "credit_record",
                "results": (create_credit_records, delete_credit_records)
            }
        
        elif filters.get("demand_modification") == "1":
            trade_demand_modification_conditions = conditions.copy()
            trade_demand_modification_conditions["demand_generation_method"] = "Trade Arrear Modification"
            if allowed_trade_licenses:
                trade_demand_modification_conditions["trade_license"] = ["in", allowed_trade_licenses]
            trd_demand_doc = frappe.get_list("Trade Demand",filters=trade_demand_modification_conditions,
                                                fields=['demand_type', 'demand_amount', 'creation', 'trade_license', 'name'])
            create_demand_records = []
            delete_demand_records = []

            for trad_demand in trd_demand_doc:

                    lic_mst_doc = frappe.get_doc("Trade License Master",trad_demand.trade_license)
                    demand_latest_records = {}
                    demand_latest_records['ulb']=lic_mst_doc.ulb_name
                    demand_latest_records['trade_id']=lic_mst_doc.name
                    demand_latest_records['trade_owner_name']=lic_mst_doc.owner_name
                    demand_latest_records['ward']=lic_mst_doc.ward_name
                    demand_latest_records['zone']=lic_mst_doc.zone_name
                    demand_latest_records['shop_add']=lic_mst_doc.houseplotbuilding_no + " " + lic_mst_doc.street + " " + lic_mst_doc.ward_name + " " + lic_mst_doc.zone_name + " " + lic_mst_doc.pincode
                    demand_latest_records['mobile_number']= lic_mst_doc.mobile
                    demand_latest_records['demand_type']= frappe.db.get_value('Trade Demand Type', trad_demand.demand_type, 'description')
                    demand_latest_records['amount']=trad_demand.demand_amount
                    demand_latest_records['year']=trad_demand.creation.year
                    demand_latest_records['month']=trad_demand.creation.month
                    
                    create_demand_records.append(demand_latest_records)

            # Trade modified Delete Credit Data
            if "posting_date" in conditions:
                conditions["creation"] = conditions.pop("posting_date")
            create_delete_trade_records = frappe.get_all(
                "Trade Modify Delete Demand",
                filters=conditions,
                fields=["creation", "demand_type", "amount",'registration_no','name'],
                order_by="creation desc",
            )

            for trade_delete in create_delete_trade_records:

                lic_mst_doc = frappe.get_doc("Trade License Master",trade_delete.registration_no)
                deleted_demand_records = {}
                deleted_demand_records['ulb']=lic_mst_doc.ulb_name
                deleted_demand_records['trade_id']=lic_mst_doc.name
                deleted_demand_records['trade_owner_name']=lic_mst_doc.owner_name
                deleted_demand_records['ward']=lic_mst_doc.ward_name
                deleted_demand_records['zone']=lic_mst_doc.zone_name
                deleted_demand_records['shop_add']=lic_mst_doc.houseplotbuilding_no + " " + lic_mst_doc.street + " " + lic_mst_doc.ward_name + " " + lic_mst_doc.zone_name + " " + lic_mst_doc.pincode
                deleted_demand_records['mobile_number']= lic_mst_doc.mobile
                deleted_demand_records['demand_type']=frappe.db.get_value('Trade Demand Type', trade_delete.demand_type, 'description')
                deleted_demand_records['amount']=trade_delete.amount
                
                delete_demand_records.append(deleted_demand_records)

            if for_excel:
                if  for_create_demand:
                    return generate_excel(create_demand_records, "Trade Arrear Correction Create Demand Report", "create_demand")
                elif for_demand_delete:
                    return generate_excel(delete_demand_records, "Trdae Arrear Correction Delete Demand Report", "delete_demand")
            if for_pdf:
                if  for_create_demand:
                    return generate_pdf(create_demand_records, filters.get("from_date"), filters.get("to_date"), "Arrear Correction Trade Report", "create_demand")
                elif for_demand_delete:
                    return generate_pdf(delete_demand_records, filters.get("from_date"), filters.get("to_date"), "Arrear Correction Trade Report", "delete_demand")

            total_results = len(create_demand_records)
            return {
                "status": "demand_record",
                "results": (create_demand_records, delete_demand_records)
            }
    
    except Exception as e:
            trade_log_error("Trade Arrear Correction Report Page", frappe.get_traceback())


@frappe.whitelist()
def generate_excel(results, report_title, type_of_report):
    workbook = openpyxl.Workbook()
    worksheet = workbook.active
    worksheet.title = report_title

    if results and type_of_report == "create_credit":
        headers = ["ULB", "Trade ID", "Trade Owner Name", "Ward", "Zone", "Shop Address", "Mobile Number", "Year", "Month", "Fees", "Penalty", "Form Fees"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("ulb") or "",
                result.get("trade_id") or "",
                result.get("trade_owner_name") or "",
                result.get("ward") or "",
                result.get("zone") or "",
                result.get("shop_add") or "",
                result.get("mobile_number") or "",
                result.get("year") or "",
                result.get("month") or "",
                result.get("fees") or 0,
                result.get("pentalty") or 0,
                result.get("form_fees") or 0
            ]
            for result in results
        ]

        for row in data_rows:
            worksheet.append(row)
    elif results and type_of_report == "delete_credit":
        headers = ["ULB", "Trade ID", "Trade Owner Name", "Ward", "Zone", "Shop Address", "Mobile Number", "Amount", "Credit Type", "Delete By", "Delete Date"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("ulb") or "",
                result.get("trade_id") or "",
                result.get("trade_owner_name") or "",
                result.get("ward") or "",
                result.get("zone") or "",
                result.get("shop_add") or "",
                result.get("mobile_number") or "",
                result.get("amount") or 0,
                result.get("credit_type") or "",
                result.get("deleted_by") or "",
                result.get("delete_date") or ""
            ]
            for result in results
        ]

        for row in data_rows:
            worksheet.append(row)
    elif results and type_of_report == "create_demand":
        headers = ["ULB", "Trade ID", "Trade Owner Name", "Ward", "Zone", "Shop Address", "Mobile Number", "Demand Type", "Amount", "Year", "Month"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("ulb") or "",
                result.get("trade_id") or "",
                result.get("trade_owner_name") or "",
                result.get("ward") or "",
                result.get("zone") or "",
                result.get("shop_add") or "",
                result.get("mobile_number") or "",
                result.get("demand_type") or "",
                result.get("amount") or 0,
                result.get("year") or "",
                result.get("month") or ""
            ]
            for result in results
        ]

        for row in data_rows:
            worksheet.append(row)
    elif results and type_of_report == "delete_demand":
        headers = ["ULB", "Trade ID", "Trade Owner Name", "Ward", "Zone", "Shop Address", "Mobile Number","Demand Type", "Amount"]
        worksheet.append(headers)

        # Preparing data similar to JS
        data_rows = [
            [
                result.get("ulb") or "",
                result.get("trade_id") or "",
                result.get("trade_owner_name") or "",
                result.get("ward") or "",
                result.get("zone") or "",
                result.get("shop_add") or "",
                result.get("mobile_number") or "",
                result.get("demand_type") or "",
                result.get("amount") or 0,
            ]
            for result in results
        ]

        for row in data_rows:
            worksheet.append(row)
    

    excel_file = BytesIO()
    workbook.save(excel_file)
    excel_file.seek(0)
    frappe.local.response.filename = f"{report_title}.xlsx"
    frappe.local.response.filecontent = excel_file.getvalue()
    frappe.local.response.type = "download"

    return frappe.local.response

@frappe.whitelist()
def generate_pdf(trade_records, from_date, to_date, report_title, title):
    from_date = format_date(from_date, "dd-MM-yyyy") if from_date else None
    to_date = format_date(to_date, "dd-MM-yyyy") if to_date else None
    
    try:
        html_content = frappe.render_template("trade_license/templates/pdf_template/mis_arrear_correction.html", {
            "transactions": trade_records,
            "from_date": from_date,
            "to_date": to_date,
            "title": title
        })
        pdf = get_pdf(html_content, {"orientation": "Landscape"})

        frappe.local.response.filename = f"{report_title}_{from_date}_{to_date}.pdf"
        frappe.local.response.filecontent = pdf
        frappe.local.response.type = "download"

        return frappe.local.response
    except Exception as e:
            trade_log_error("Generate Trade Arrear Collection MIS Pdf", frappe.get_traceback())