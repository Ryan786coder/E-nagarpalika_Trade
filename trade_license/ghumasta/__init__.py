import frappe
import json
from frappe.utils import now,get_datetime
import requests
from trade_license.utils.common import trade_log_error
from requests.auth import HTTPBasicAuth
import base64

class Ghumasta:
    def __init__(self):
        self.settings = frappe.get_doc("Ghumasta Settings", "Ghumasta Settings")
        self.timestamp = get_datetime(now()).strftime("%d%m%Y%H%M%S")

    def get_ghumasta_details(self, ghumasta_id):
        url = self.settings.url
        payload = {}
        payload = {
            "SERVICETYPE": self.settings.service_type,
            "APPNO": ghumasta_id,
            "CLIENTID": self.settings.client_id
        }
        
        username = self.settings.client_id
        password = self.settings.get_password('password')
        auth_token = base64.b64encode(f"{username}:{password}".encode()).decode()
        headers = {"Content-Type": "application/json","Authorization": f"Basic {auth_token}",}
        
        try:
            response = requests.post(url, headers=headers, data=json.dumps(payload))
            response_text = response.text
            clean_response = response_text.replace('ï»¿', '')

            output = json.loads(clean_response)
            return output
        except Exception as e:
            trade_log_error("failed to validate documents",frappe.get_traceback())


@frappe.whitelist()
def get_details(ghumasta_no=None,internal=False,api=False):
    if not ghumasta_no:
        if internal:
            return {"status":500,"msg":"Invalid ghumasta number"}
        else:
            frappe.throw("Invalid ghumasta number")
    ghumasta = Ghumasta()
    details = ghumasta.get_ghumasta_details(ghumasta_no)
    
    return details