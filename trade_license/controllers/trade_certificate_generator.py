import frappe
from frappe import _
from frappe.utils import get_url, formatdate
from frappe.utils.pdf import get_pdf
from frappe.utils.file_manager import save_file
from trade_license.utils.common import (
    trade_log_error, get_logo, get_address_from_registration_no,
	get_subtitle, generate_qr_code, get_citizen_url)


def generate_certificate_pdf(TL_master_data=None, receipt_no=None, language="en", assessment_year=None):
    """
    Wrapper function for backward compatibility.
    Internally uses the class-based generator.
    """
    generator = TradeCertificateGenerator(TL_master_data, receipt_no, language,assessment_year)
    return generator.generate()


class TradeCertificateGenerator:
    """
    Generates PDF certificate for Trade License with validations and modular logic.
    """

    def __init__(self, tl_master_data=None, receipt_no=None, language="en",assessment_year=None):
        self.tl_master_data = tl_master_data
        self.receipt_no = receipt_no
        self.language = language.lower() if language.lower() in ["en", "hi"] else "en"
        self.certificate = None
        self.fiscal_year_value = None
        self.template_data = None
        self.html_template = None
        self.pdf_content = None
        self.file_doc = None
        self.assessment_year = assessment_year

        # Set language context
        frappe.local.lang = self.language

        # Run validations first
        self._validate_inputs()

    def _validate_inputs(self):
        """Validate required inputs before proceeding."""
        if not self.tl_master_data:
            frappe.throw(_("No trade license master data found for the provided registration number."))

        if not self.receipt_no:
            frappe.throw(_("Receipt number is mandatory to generate certificate."))

    def _fetch_active_certificate(self):
        """Fetch active Trade Certificate linked to master data and receipt."""
        filters = {
            "parent": self.tl_master_data.name,
            "certificate_status": "Active",
        }

        # When assessment_year is passed, use it for precise year filtering
        if self.assessment_year:
            filters["certificate_year"] = self.assessment_year

        # Always filter by receipt when available
        if self.receipt_no:
            filters["receipt_no"] = self.receipt_no

        certificates = frappe.get_all(
            "Trade Certificate",
            filters=filters,
            fields=["dispatch_no", "certificate_year", "issue_date",
                    "end_date", "name", "is_nonveg"]
        )

        if not certificates:
            frappe.throw(_(
                f"No active certificate found for {self.tl_master_data.name} "
                f"(Year: {self.assessment_year or 'N/A'}, "
                f"Receipt: {self.receipt_no or 'N/A'})"
            ))

        self.certificate = certificates[0]
        return self.certificate

    def _fetch_fiscal_year(self):
        """Fetch fiscal year dates based on certificate year."""
        fy = frappe.db.get_value(
            "Fiscal Year",
            {"name": self.certificate.certificate_year},
            ["year_start_date", "year_end_date"],
            as_dict=True
        )
        if not fy:
            frappe.throw(_("Fiscal Year data missing for certificate year."))
        self.fiscal_year_value = fy
        return fy

    def _prepare_main_data(self):
        """Prepare main data dictionary for template rendering."""
        address = get_address_from_registration_no(self.tl_master_data.name)
        citizen_url = get_citizen_url()
        logo_url = get_logo(self.tl_master_data.ulb)
        qr_code_image = generate_qr_code(self.tl_master_data.name, citizen_url)
        total_amount_sum = sum(item.total_amount for item in self.tl_master_data.license_item_details or [])
        base_url = get_url()

        owner_photo = f"{base_url}{self.tl_master_data.owner_profile_picture}" if self.tl_master_data.owner_profile_picture else ""
        logo_photo = f"{base_url}{logo_url}" if logo_url else ""
        borderimage = f"{base_url}/assets/trade_license/ss.svg"
        joint_partner = self.tl_master_data.joint_partner.capitalize() if self.tl_master_data.joint_partner else ""

        trade_type = frappe.db.get_value("Trade Type", {"trade_type_id": self.tl_master_data.trade_type}, "type") or self.tl_master_data.trade_type
        firm_type = frappe.db.get_value("Type of firms", {"firm_type_id": self.tl_master_data.firm_type}, "type_of_firm") or self.tl_master_data.firm_type

        return {
            "ulb_name": self.tl_master_data.ulb_name,
            "fiscal_year": self.certificate.certificate_year,
            "license_number": self.certificate.dispatch_no,
            "license_fee": total_amount_sum,
            "registration_number": self.tl_master_data.name,
            "date": self.tl_master_data.application_date.strftime('%d-%m-%Y') if self.tl_master_data.application_date else "",
            "ward": self.tl_master_data.ward_name or "",
            "zone": self.tl_master_data.zone_name or "",
            "applicant_name": self.tl_master_data.owner_name.title(),
            "father_name": self.tl_master_data.father_name.title() if self.tl_master_data.father_name else "",
            "joint_partner": joint_partner,
            "address": address,
            "mobile_number": self.tl_master_data.mobile,
            "firm_name": self.tl_master_data.firm_name.title() if self.tl_master_data.firm_name else "",
            "license_validity_from": formatdate(self.fiscal_year_value.year_start_date),
            "license_validity_to": formatdate(self.fiscal_year_value.year_end_date),
            "qr_code": qr_code_image,
            "owner_photo": owner_photo,
            "relation": self.tl_master_data.owner_relationship,
            "trade_type": trade_type,
            "firm_type": firm_type,
            "partner_details": self.tl_master_data.partner_details,
            "logo_photo": logo_photo,
            "borderimage": borderimage,
            "sub_title": get_subtitle(self.tl_master_data.ulb)
        }

    def _build_template_data_for_standard_ulb(self, main_data):
        """Build template data when ULB does NOT have rate template."""
        license_items = []
        total_amount_sum = 0

        for item in self.tl_master_data.license_item_details:
            service_charge = frappe.db.get_value(
                "Trade Item Price",
                {
                    "item_code": item.item_code,
                    "ulb": self.tl_master_data.ulb,
                    "trade_type": self.tl_master_data.trade_type
                },
                "service_charge"
            ) or 0

            separate_charge = frappe.db.get_value(
                "Trade Item Price",
                {
                    "item_code": item.item_code,
                    "ulb": self.tl_master_data.ulb,
                    "apply_separate_charges_for_first_and_renewal": 1
                },
                "apply_separate_charges_for_first_and_renewal"
            )

            rate = item.rate
            total_amount = (item.rate or 0) * (item.quantity or 0)

            if separate_charge:
                is_first_collection = frappe.db.get_value(
                    "Trade Collection",
                    {
                        "registration_no": self.tl_master_data.name,
                        "name": self.receipt_no,
                        "deleted": 0
                    },
                    "is_first_collection"
                )
                rate_dict = frappe.db.get_value(
                    "Trade Item Price",
                    {
                        "item_code": item.item_code,
                        "trade_type": self.tl_master_data.trade_type,
                        "ulb": self.tl_master_data.ulb
                    },
                    ["rate", "renewal_rate"],
                    as_dict=1
                )
                rate = rate_dict.get("rate") if is_first_collection else rate_dict.get("renewal_rate")
                total_amount = rate * (item.quantity or 1)

            item_details = {
                "item_code": item.item_code,
                "description": item.description,
                "description_in_hindi": item.description_in_hindi,
                "rate": rate,
                "quantity": item.quantity,
                "service_charge": service_charge,
                "total_amount": total_amount
            }
            license_items.append(item_details)
            total_amount_sum += (total_amount or 0) + (service_charge * (item.quantity or 0))

        main_data['license_fee'] = total_amount_sum
        return {"main_data": main_data, "table_data": license_items, "lang": self.language}

    def _build_template_data_for_rate_template_ulb(self, main_data):
        """Build template data when ULB has rate template."""
        trade_rate_details_dic = {
            "firm_size_in_sq_feet": self.tl_master_data.firm_size_in_sq_feet,
            "trade_firm_type": self.tl_master_data.trade_firm_type,
            "form_fees": self.tl_master_data.form_fees or 0.0,
            "firm_type_wise_rate": self.tl_master_data.firm_type_wise_rate,
            "total_amount": self.tl_master_data.total_amount or 0.0
        }
        main_data['license_fee'] = self.tl_master_data.total_amount or 0.0
        return {"main_data": main_data, "table_data": [trade_rate_details_dic], "lang": self.language}

    def _select_template(self):
        """Select appropriate HTML template based on business rules."""
        if self.certificate.is_nonveg == 1:
            return "nonveg_certificate_template.html"
        elif frappe.db.exists("Trade ULB Rate Template", self.tl_master_data.ulb):
            return "rate_wise_certificate_template.html"
        else:
            return "certificate_template.html"

    def _render_html(self):
        """Render HTML from selected template and data."""
        template_path = f"trade_license/trade_license/page/trade_certificate/{self.html_template}"
        self.html_content = frappe.render_template(template_path, {"template_data": self.template_data})
        return self.html_content

    def _generate_pdf(self):
        """Generate PDF from rendered HTML."""
        self.pdf_content = get_pdf(self.html_content)
        if not self.pdf_content:
            frappe.throw(_("PDF generation failed. Check template or data."))
        return self.pdf_content

    def _save_pdf_file(self):
        """Save generated PDF as File Doc and link to Trade Certificate."""
        filename = f"trade_certificate_{self.tl_master_data.name}_{self.language}.pdf"
        self.file_doc = save_file(
            filename,
            self.pdf_content,
            "Trade License Master",
            self.tl_master_data.name,
            df="certificate_with_signature",
            is_private=1
        )

        # Update certificate record
        frappe.db.set_value(
            "Trade Certificate",
            {"name": self.certificate.name},
            "certificate_with_signature",
            self.file_doc.file_url
        )
        frappe.db.commit()

        return self.file_doc

    def generate(self):
        """
        Main method to orchestrate the entire certificate generation process.
        Returns dict with file_doc and certificate info.
        """
        try:
            # Step 1: Fetch certificate
            self._fetch_active_certificate()

            # Step 2: Fetch fiscal year
            self._fetch_fiscal_year()

            # Step 3: Prepare main data
            main_data = self._prepare_main_data()

            # Step 4: Build template data based on ULB type
            valid_ulb = frappe.db.exists("Trade ULB Rate Template", self.tl_master_data.ulb)
            if valid_ulb:
                self.template_data = self._build_template_data_for_rate_template_ulb(main_data)
            else:
                self.template_data = self._build_template_data_for_standard_ulb(main_data)

            # Safety check
            if not self.template_data:
                frappe.throw(_("Template data could not be generated for this certificate."))

            # Step 5: Select template
            self.html_template = self._select_template()

            # Step 6: Render HTML
            self._render_html()

            # Step 7: Generate PDF
            self._generate_pdf()

            # Step 8: Save file and update DB
            self._save_pdf_file()

            return {
                "file_doc": self.file_doc,
                "certificate": self.certificate
            }

        except Exception as e:
            trade_log_error("Certificate PDF Generation Error in TradeCertificateGenerator", frappe.get_traceback())
            frappe.log_error(frappe.get_traceback(), _("Trade Certificate PDF Generation Failed"))
            frappe.throw(_("An error occurred while generating the PDF. Please try again."))