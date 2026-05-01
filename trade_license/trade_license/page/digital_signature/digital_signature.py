from frappe import _
import frappe
import json
from trade_license.utils.common import trade_log_error,fetch_address, send_sms_template_trade_license
from enp_integration.emudra import emudra_verification
import os
from trade_license.utils.common import generate_certificate_pdf, trade_log_error
from frappe.utils import getdate, nowdate
from erpnext.accounts.utils import get_fiscal_year
import random
import string

@frappe.whitelist()
def fetch_trade_item_filtered_data(page=1, page_size=25, for_excel=False, for_pdf=False, **filters):
    page = int(page)
    page_size = int(page_size)
    start = 0 if for_excel or for_pdf else (page - 1) * page_size

    # Step 1: Build cert conditions
    cert_conditions = {
        "certificate_status": "Active",
        "digital_signature": 0,
        "certificate_year": filters.get("fiscal_year")
    }

    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    if from_date and to_date:
        cert_conditions["issue_date"] = ["between", [from_date, to_date]]
    elif from_date:
        cert_conditions["issue_date"] = [">=", from_date]
    elif to_date:
        cert_conditions["issue_date"] = ["<=", to_date]
        
               

    # Fetch all valid certificate parents
    valid_cert_parents = frappe.get_all(
        "Trade Certificate",
        filters=cert_conditions,
        fields=["parent"]
    )
    parent_names = list({d["parent"] for d in valid_cert_parents})

    if not parent_names:
        return {"results": [], "total_results": 0}

    # Step 2: Build TL conditions
    tl_conditions = [["name", "in", parent_names]]  # start with only TLs with valid certificates

    if filters.get("ulb_city_code"):
        tl_conditions.append(["ulb", "=", filters["ulb_city_code"]])
    if filters.get("firm_name"):
        tl_conditions.append(["firm_name", "like", f"%{filters['firm_name']}%"])
    if filters.get("mobile"):
        tl_conditions.append(["mobile", "=", filters['mobile']])
    if filters.get("registration_number"):
        tl_conditions.append(["name", "like", f"%{filters['registration_number']}%"])
    if filters.get("application_no"):
        tl_conditions.append(["application_no", "like", f"%{filters['application_no']}%"])
    if filters.get("old_registration_number"):
        tl_conditions.append(["old_registration_no", "like", f"%{filters['old_registration_number']}%"])
    if filters.get("applicant"):
        tl_conditions.append(["owner_name", "like", f"%{filters['applicant']}%"])

    # Step 3: Get all TL names matching conditions
    all_names = [d.name for d in frappe.get_all("Trade License Master", filters=tl_conditions, fields=["name"], order_by="creation desc")]

    total_count = len(all_names)
    if total_count == 0:
        return {"results": [], "total_results": 0}

    # Step 4: Paginate
    paginated_names = all_names[start:start + page_size]

    # Step 5: Fetch TL records
    trade_records = frappe.get_list(
        "Trade License Master",
        filters=[["name", "in", paginated_names]],
        fields=[
            "name", "status", "owner_name", "application_no", "firm_name",
            "houseplotbuilding_no", "mobile", "ward", "zone", "city", "street", "pincode"
        ],
        order_by="creation desc"
    )

    # Step 6: Map ward/zone names
    ward_ids = list({r["ward"] for r in trade_records if r.get("ward")})
    zone_ids = list({r["zone"] for r in trade_records if r.get("zone")})

    ward_map = {d["name"]: d["ward_name"] for d in frappe.get_all("Ward", filters={"name": ["in", ward_ids]}, fields=["name", "ward_name"])}
    zone_map = {d["name"]: d["zone_name"] for d in frappe.get_all("Zone", filters={"name": ["in", zone_ids]}, fields=["name", "zone_name"])}

    results = []
    for r in trade_records:
        ward_name = ward_map.get(r["ward"]) or ""
        zone_name = zone_map.get(r["zone"]) or ""
        firm_address = fetch_address(r, ward_name, zone_name)
        r["ward"] = ward_name
        r["zone"] = zone_name
        r["address"] = firm_address
        results.append(r)

    return {
        "results": results,
        "total_results": total_count
    }



@frappe.whitelist()
def fetch_trade_item_filtered_data_new_renew(page=1, page_size=25, for_excel=False, for_pdf=False, **filters):
    page = int(page)
    page_size = int(page_size)
    start = 0 if for_excel or for_pdf else (page - 1) * page_size

    certificate_type = (filters.get("certificate_type") or "").strip().lower()
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")

    query_conditions = """
        tc.certificate_status = 'Active'
        AND tc.digital_signature = 0
    """

    params = {}

    if filters.get("fiscal_year"):
        query_conditions += " AND tc.certificate_year = %(fiscal_year)s"
        params["fiscal_year"] = filters["fiscal_year"]

    if from_date and to_date:
        query_conditions += " AND tc.issue_date BETWEEN %(from_date)s AND %(to_date)s"
        params["from_date"] = from_date
        params["to_date"] = to_date
    elif from_date:
        query_conditions += " AND tc.issue_date >= %(from_date)s"
        params["from_date"] = from_date
    elif to_date:
        query_conditions += " AND tc.issue_date <= %(to_date)s"
        params["to_date"] = to_date

    # Add is_first_collection condition based on certificate_type
    if certificate_type == "new":
        query_conditions += " AND col.is_first_collection = 1"
    elif certificate_type == "renewal":
        query_conditions += " AND col.is_first_collection = 0"
    # 'all' → no additional filter

    query = f"""
        SELECT DISTINCT tc.parent
        FROM `tabTrade Certificate` tc
        INNER JOIN `tabTrade Collection` col ON col.name = tc.receipt_no
        WHERE {query_conditions}
    """

    valid_cert_parents = frappe.db.sql(query, params, as_dict=True)
    parent_names = [d["parent"] for d in valid_cert_parents]


    if not parent_names:
        return {"results": [], "total_results": 0}

    # Step 2: Build TL conditions
    tl_conditions = [["name", "in", parent_names]]  # start with only TLs with valid certificates

    if filters.get("ulb_city_code"):
        tl_conditions.append(["ulb", "=", filters["ulb_city_code"]])
    if filters.get("firm_name"):
        tl_conditions.append(["firm_name", "like", f"%{filters['firm_name']}%"])
    if filters.get("mobile"):
        tl_conditions.append(["mobile", "=", filters['mobile']])
    if filters.get("registration_number"):
        tl_conditions.append(["name", "like", f"%{filters['registration_number']}%"])
    if filters.get("application_no"):
        tl_conditions.append(["application_no", "like", f"%{filters['application_no']}%"])
    if filters.get("old_registration_number"):
        tl_conditions.append(["old_registration_no", "like", f"%{filters['old_registration_number']}%"])
    if filters.get("applicant"):
        tl_conditions.append(["owner_name", "like", f"%{filters['applicant']}%"])

    # Step 3: Get all TL names matching conditions
    all_names = [d.name for d in frappe.get_all("Trade License Master", filters=tl_conditions, fields=["name"], order_by="creation desc")]

    total_count = len(all_names)
    if total_count == 0:
        return {"results": [], "total_results": 0}

    # Step 4: Paginate
    paginated_names = all_names[start:start + page_size]

    # Step 5: Fetch TL records
    trade_records = frappe.get_list(
        "Trade License Master",
        filters=[["name", "in", paginated_names]],
        fields=[
            "name", "status", "owner_name", "application_no", "firm_name",
            "houseplotbuilding_no", "mobile", "ward", "zone", "city", "street", "pincode"
        ],
        order_by="creation desc"
    )

    # Step 6: Map ward/zone names
    ward_ids = list({r["ward"] for r in trade_records if r.get("ward")})
    zone_ids = list({r["zone"] for r in trade_records if r.get("zone")})

    ward_map = {d["name"]: d["ward_name"] for d in frappe.get_all("Ward", filters={"name": ["in", ward_ids]}, fields=["name", "ward_name"])}
    zone_map = {d["name"]: d["zone_name"] for d in frappe.get_all("Zone", filters={"name": ["in", zone_ids]}, fields=["name", "zone_name"])}

    results = []
    for r in trade_records:
        ward_name = ward_map.get(r["ward"]) or ""
        zone_name = zone_map.get(r["zone"]) or ""
        firm_address = fetch_address(r, ward_name, zone_name)
        r["ward"] = ward_name
        r["zone"] = zone_name
        r["address"] = firm_address
        results.append(r)

    return {
        "results": results,
        "total_results": total_count
    }




@frappe.whitelist()
def digi_sign_method(name):
    latest_trade_cert_name = frappe.get_all(
        "Trade Certificate",
        filters={
            "parent": name,
            "certificate_status": "Active"
        },
        fields=["name","ulb","certificate_with_signature"],
        order_by="creation desc",
        limit=1
    )
    if latest_trade_cert_name:
        e_sign_url=emudra_verification(latest_trade_cert_name[0].ulb,"Trade License Master",name, "certificate_with_signature",latest_trade_cert_name[0].certificate_with_signature)
        return e_sign_url, latest_trade_cert_name[0].name, name


@frappe.whitelist()
def update_digi_sign(digi_id,e_sig_url,user_info, ulb):
    try:
        user = json.loads(user_info)
        trade_doc = frappe.get_doc("Trade Certificate", {"name":digi_id})
        trade_doc.digital_signature = True
        trade_doc.certificate_with_signature = e_sig_url
        trade_doc.flags.ignore_permissions = True
        trade_doc.save()
        frappe.db.commit()
        try:
            ulb_name=frappe.db.get_value("ULB", ulb, "ulb_name") if ulb else None
            sms_content=f"रिय {user['owner_name']} जी, आपके व्यवसाय मेसर्स {user['firm_name']} के व्यापार अनुज्ञप्ति प्रमाण-पत्र (ट्रेड लाइसेंस) हेतु किये गए आवेदन क्रमांक {user['name']} के सापेक्ष्य में ई-मुद्रा डिजिटल सिग्नेचर द्वारा डिजिटल प्रमाण-पत्र जारी हो गया है| कृपया डिजिटल प्रमाण-पत्र प्राप्त करने हेतु enagarpalika.mp.gov.in पर क्लिक करें अथवा {ulb_name} नगरीय निकाय कार्यालय से संपर्क करें | नगरीय विकास एवं आवास विभाग, मध्य प्रदेश शासन द्वारा सूचनार्थ|",
            sms_template_id="1007733239991651149"
            error_log = "Error Send SMS Template for Digital Signature",
            response=send_sms_template_trade_license(user['mobile'],sms_content,sms_template_id,error_log)
            return response
        except Exception as e:
            trade_log_error(" update_digi_sign Error Send SMS Template for Digital Signature", frappe.get_traceback(), request_data=str(user))

    except Exception as e:
        trade_log_error("Trade Certificate Update Signature Failed", frappe.get_traceback())


@frappe.whitelist()
def error_log_digital_signature(trade_id=None, error_message=None, error_stack=None):
    try:
        log_msg = f"JS Error while checking digital signature for Trade ID {trade_id or 'N/A'}"
        log_detail = f"\nError Message: {error_message}\nError Stack:\n{error_stack}"
        trade_log_error(log_msg, log_detail,trade_id=trade_id)
    except Exception as e:
        trade_log_error("Trade Certificate JS Error Logging Failed", frappe.get_traceback(),trade_id=trade_id)


@frappe.whitelist()
def download_without_ds_certificate_pdf(registration_no,fiscal_year):
    file_url = frappe.get_value(
        "Trade Certificate",
        {
            "digital_signature": 0,
            "parent": registration_no,
            "certificate_status": "Active"
        },
        "certificate_with_signature"
    )

    if not file_url or not file_url.startswith("/private/files/"):
        fetch_certificate_data(registration_no,fiscal_year)
        #frappe.throw(_("Invalid or missing file path."))
    return {
        "file_url": file_url
    }


def get_total_filtered_trade_licenses(conditions):
    filters_sql = "1=1"
    values = []
    if "firm_name" in conditions:
        filters_sql += " AND tlm.firm_name LIKE %s"
        values.append(f"%{conditions['firm_name'][1]}%")
    if "mobile" in conditions:
        filters_sql += " AND tlm.mobile = %s"
        values.append(conditions["mobile"])
    if "ulb" in conditions:
        filters_sql += " AND tlm.ulb = %s"
        values.append(conditions["ulb"])
    if "name" in conditions:
        filters_sql += " AND tlm.name LIKE %s"
        values.append(f"%{conditions['name'][1]}%")
    if "application_no" in conditions:
        filters_sql += " AND tlm.application_no LIKE %s"
        values.append(f"%{conditions['application_no'][1]}%")
    if "old_registration_no" in conditions:
        filters_sql += " AND tlm.old_registration_no LIKE %s"
        values.append(f"%{conditions['old_registration_no'][1]}%")
    if "owner_name" in conditions:
        filters_sql += " AND tlm.owner_name LIKE %s"
        values.append(f"%{conditions['owner_name'][1]}%")
    return frappe.db.sql(f"""
        SELECT COUNT(DISTINCT tlm.name)
        FROM `tabTrade License Master` tlm
        INNER JOIN `tabTrade Certificate` tc ON tc.parent = tlm.name
        WHERE {filters_sql}
          AND tc.certificate_status = 'Active'
          AND tc.digital_signature = 0
    """, values)[0][0]
    
    
   
def fetch_certificate_data(trade_license,fiscal_year):
    trade_license_data = frappe.get_doc("Trade License Master",trade_license)
   
    failed_licenses = []
    for certificate in trade_license_data.license_certificate:
        if (certificate.certificate_year == fiscal_year ):
            receipt_no = frappe.db.get_value("Trade Collection",{"registration_no":trade_license , "assessment_year":fiscal_year},"name")
            certificate_details = frappe.get_all("Trade Certificate",
                {"parent":trade_license,"certificate_status":"Active","certificate_year":fiscal_year},
                ["dispatch_no","certificate_year","issue_date","end_date","name","is_nonveg","receipt_no"]) 
            # certificate.receipt_no == self.receipt_no):
            response = generate_certificate_pdf(trade_license_data,receipt_no)
            if not response:
                failed_licenses.append(trade_license)
            break
    else:
        updated_license = update_license(trade_license_data,fiscal_year,trade_license)
        if updated_license:
            receipt_no = frappe.db.get_value("Trade Collection",{"registration_no":trade_license , "assessment_year":fiscal_year},"name")
            response = generate_certificate_pdf(trade_license_data,receipt_no)
            if not response:
                failed_licenses.append(trade_license)
    
   
		
def update_license(trade_license_data,fiscal_year,trade_license):
    existing_license = trade_license_data
    if not existing_license:
        frappe.throw(_(f"A Trade Collection does not exists for the Cashdesk ID"))
        return False
    license_data = get_license_details(existing_license,fiscal_year,trade_license)
    
    if (license_data):
        existing_license.append('license_certificate',license_data)
        existing_license.save(ignore_permissions=True)
        return existing_license
    else:
        try:
            receipt_no = frappe.db.get_value(
                "Trade Collection",
                {"registration_no": trade_license, "assessment_year": fiscal_year},
                "name"
            )

            if not receipt_no:
                frappe.throw(_("Receipt not found for Trade License {0}".format(trade_license)))
                return False
            issue_date = frappe.get_value("Trade Collection",receipt_no,"posting_date")
         
            ulb_code = str(trade_license_data.ulb)  
            random_number = str(random.randint(10000000, 99999999))
            dispatch_no = f"{ulb_code}-{random_number}"
            
            
            new_certificate = frappe.get_doc({
                "doctype": "Trade Certificate",
                "parent": trade_license,
                "parenttype": "Trade License Master",
                "parentfield": "license_certificate",
                "certificate_year": fiscal_year,
                "dispatch_no": dispatch_no,
                "receipt_no": receipt_no,
                "certificate_status": "Active",
                "issue_date": issue_date,
                "end_date": get_fiscal_year(nowdate(), verbose=1)[2],
                "ulb": trade_license_data.ulb,
                "is_nonveg": 0  
            })

            new_certificate.insert(ignore_permissions=True)
            frappe.db.commit()
            
            # Optionally, log success
            frappe.logger().info(f"Manually created Trade Certificate for {trade_license} (Year: {fiscal_year})")

            return trade_license_data  # o
        
        except Exception as e:
            frappe.log_error(frappe.get_traceback(), "Failed to manually create Trade Certificate")
            return False

def get_license_details(license_doc,fiscal_year,trade_license):
    try:
        date = nowdate()
        year = date.year
        month = date.month
        latest_dispatch = frappe.get_all(
            "Trade Certificate",
            filters={
                "dispatch_no": ["like", f"{license_doc.ulb}-{month}-{year}-%"]
            },
            fields=["dispatch_no"],
            order_by="creation DESC",
            limit_page_length=1
        )

        
        if latest_dispatch:
            last_dispatch_no = latest_dispatch[0]["dispatch_no"]
            last_sequence = int(last_dispatch_no.split("-")[-1])
            new_sequence = last_sequence + 1
        else:
            new_sequence = 1 

        formatted_seq = f"{new_sequence:08d}"
        dispatch_no = f"{license_doc.ulb}-{month}-{year}-{formatted_seq}"

        while frappe.db.exists("Trade Certificate", {"dispatch_no": dispatch_no}):
            new_sequence += 1
            formatted_seq = f"{new_sequence:08d}"
            dispatch_no = f"{license_doc.ulb}-{month}-{year}-{formatted_seq}"

        result = {}

        # Get all trade types marked as non-veg
        nonveg_trade_types = frappe.get_all(
            "Trade Type",
            filters={"is_nonveg": 1},
            pluck="name"  # returns a flat list of trade type names
        )

        # Get all item codes from Trade Item Price where trade_type is in the non-veg trade types
        if nonveg_trade_types:
            trade_items = frappe.get_all(
                "Trade Item Price",
                filters={"trade_type": ["in", nonveg_trade_types]},
                pluck="item_code"
            )
        else:
            trade_items = []

        # Determine if any of the license item details match
        result = {}
        result['is_nonveg'] = 0  # default

        if trade_items:
            for item in license_doc.license_item_details:
                if item.item_code in trade_items:
                    result['is_nonveg'] = 1
                    break  # no need to check further
            
        receipt_no = frappe.db.get_value("Trade Collection",{"registration_no":trade_license , "assessment_year":fiscal_year},"name")
        result['dispatch_no'] = dispatch_no
        result['certificate_year'] = fiscal_year
        issue_date = frappe.get_value("Trade Collection",receipt_no,"posting_date")
        result['issue_date'] = issue_date if issue_date else nowdate()
        result['certificate_status'] = "Active"
        result['receipt_no'] = receipt_no
        result['ulb'] = license_doc.ulb
        result['end_date'] = get_fiscal_year(nowdate(), verbose=1)[2]
        return result
    except Exception as e:
        trade_log_error("Failed to add license data for license certificate", frappe.get_traceback())
