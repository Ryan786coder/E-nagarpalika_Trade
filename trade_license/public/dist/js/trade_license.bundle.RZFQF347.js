(() => {
  // ../trade_license/trade_license/public/js/trade_license.bundle.js
  frappe.provide("trade_license");
  trade_license.openSamagraIdDialogTrade = function(frm) {
    $(document).on("click", "#samagra-trade-button", function() {
      trade_license.updateSamagraTradeDetailsDialog(frm, add_flag = true, update_flag = false);
    });
  };
  trade_license.update_mobile_no_dialog = (frm) => {
    const dialog = new frappe.ui.Dialog({
      title: __("Enter Mobile No and OTP"),
      static: true,
      fields: [
        {
          label: __("New Mobile No"),
          fieldname: "mobile_no",
          fieldtype: "Data",
          reqd: 1,
          onchange: function() {
            dialog.fields_dict.msgbtn.$wrapper.empty();
          }
        },
        {
          fieldname: "msgbtn",
          fieldtype: "HTML"
        },
        {
          label: __("OTP"),
          fieldname: "otp",
          fieldtype: "Data",
          hidden: 1
        },
        {
          fieldname: "error_message",
          fieldtype: "HTML",
          options: "",
          hidden: 1
        }
      ],
      primary_action_label: __("Submit"),
      primary_action: async function(values) {
        dialog.set_message(__("Sending OTP...."));
        if (!dialog.fields_dict.otp.df.hidden) {
          await verify_otp_and_update_mobile(frm, values.otp, values.mobile_no, dialog);
        } else {
          await validate_mobile_no(frm, values.mobile_no, dialog);
        }
        dialog.clear_message();
      },
      secondary_action_label: __("Discard"),
      secondary_action: function() {
        dialog.hide();
      }
    });
    dialog.show();
  };
  var verify_otp_and_update_mobile = async (frm, otp, mobile_number, dialog) => {
    frappe.call({
      method: "enp_integration.controllers.otp.validate_otp",
      args: {
        purpose: "Update Mobile No",
        otp,
        mobile: mobile_number
      },
      callback: function(r) {
        if (r.message) {
          if (frm.doc.water_connection_id != "") {
            frappe.call({
              method: "update_mobile_number",
              doc: frm.doc,
              args: {
                mobile_number
              },
              freeze: true,
              freeze_message: __("Updating Mobile No..."),
              callback: function(r2) {
                cur_frm.refresh_field("mobile_number");
                dialog.hide();
              },
              error: function(error) {
                frappe.msgprint({
                  title: __("Error"),
                  indicator: "red",
                  message: __("Failed to update Mobile No! Please try again.")
                });
                dialog.hide();
              }
            });
          }
        } else {
          dialog.fields_dict.error_message.$wrapper.html(`<div class="alert alert-danger" role="alert">Invalid OTP, please try again.</div>`);
          dialog.fields_dict.error_message.df.hidden = 0;
          dialog.fields_dict.error_message.refresh();
        }
      }
    });
  };
  var validate_mobile_no = async (frm, mobile_no, dialog) => {
    if (mobile_no) {
      const mobilePattern = /^[0-9]{10}$/;
      if (!mobilePattern.test(mobile_no)) {
        dialog.fields_dict.msgbtn.$wrapper.empty();
        dialog.fields_dict.msgbtn.$wrapper.html(`<div class="alert alert-danger" role="alert">Invalid mobile number. Please provide a valid mobile number.</div>`);
        dialog.fields_dict.otp.df.hidden = 1;
        dialog.fields_dict.otp.refresh();
        dialog.fields_dict.mobile_no.refresh();
      } else {
        try {
          await frappe.call({
            method: "enp_integration.controllers.otp.generate_otp",
            args: {
              purpose: "Update Mobile No",
              mobile: mobile_no
            },
            callback: function(r) {
              if (r.message) {
                dialog.fields_dict.msgbtn.$wrapper.empty();
                dialog.fields_dict.otp.df.hidden = 0;
                dialog.fields_dict.otp.df.reqd = 1;
                dialog.fields_dict.mobile_no.df.read_only = 1;
                dialog.fields_dict.otp.refresh();
                dialog.fields_dict.mobile_no.refresh();
                dialog.fields_dict.error_message.$wrapper.empty();
                dialog.fields_dict.error_message.df.hidden = 1;
                dialog.fields_dict.error_message.refresh();
              }
            },
            error: function(error) {
              dialog.fields_dict.msgbtn.$wrapper.empty();
              dialog.fields_dict.msgbtn.$wrapper.html(`<div class="alert alert-danger" role="alert">${error}</div>`);
              dialog.fields_dict.otp.df.hidden = 1;
              dialog.fields_dict.otp.refresh();
              dialog.fields_dict.mobile_no.refresh();
            }
          });
        } catch (err) {
          dialog.fields_dict.msgbtn.$wrapper.empty();
          dialog.fields_dict.msgbtn.$wrapper.html(`<div class="alert alert-danger" role="alert">Unexpected error occurred. Please try again.</div>`);
          dialog.fields_dict.otp.df.hidden = 1;
          dialog.fields_dict.otp.refresh();
          dialog.fields_dict.mobile_no.refresh();
        }
      }
    }
  };
  trade_license.updateSamagraTradeDetailsDialog = function(frm, add_flag2 = false, update_flag2 = true) {
    let samagra_details = {};
    const dialog = new frappe.ui.Dialog({
      title: __("Enter Samagra ID and OTP"),
      static: true,
      fields: [
        {
          label: __("Samagra ID"),
          fieldname: "samagra_id",
          fieldtype: "Data",
          reqd: 1,
          onchange: function() {
            dialog.fields_dict.msgbtn.$wrapper.empty();
          }
        },
        {
          fieldname: "msgbtn",
          fieldtype: "HTML"
        },
        {
          label: __("OTP"),
          fieldname: "otp",
          fieldtype: "Data",
          hidden: 1
        },
        {
          fieldname: "error_message",
          fieldtype: "HTML",
          options: "",
          hidden: 1
        }
      ],
      primary_action_label: __("Submit"),
      primary_action: async function(values) {
        dialog.set_message(__("Sending OTP...."));
        if (!dialog.fields_dict.otp.df.hidden) {
          await verifyOtpForSAF(frm, values.otp, samagra_details, dialog, add_flag2, update_flag2);
        } else {
          samagra_details = await fetchSamagraDetails(frm, values.samagra_id, dialog);
        }
        dialog.clear_message();
      },
      secondary_action_label: __("Discard"),
      secondary_action: function() {
        dialog.hide();
      }
    });
    dialog.show();
  };
  async function fetchSamagraDetails(frm, samagra_id, dialog) {
    return new Promise((resolve, reject) => {
      frappe.call({
        method: "enp_integration.samagra.get_details",
        args: {
          samagra_no: samagra_id,
          internal: true
        },
        callback: function(r) {
          if (r.message.status !== 500) {
            dialog.fields_dict.msgbtn.$wrapper.empty();
            dialog.fields_dict.otp.df.hidden = 0;
            dialog.fields_dict.otp.df.reqd = 1;
            dialog.fields_dict.samagra_id.df.read_only = 1;
            dialog.fields_dict.otp.refresh();
            dialog.fields_dict.samagra_id.refresh();
            dialog.fields_dict.error_message.$wrapper.empty();
            dialog.fields_dict.error_message.df.hidden = 1;
            dialog.fields_dict.error_message.refresh();
            resolve(r.message);
          } else {
            dialog.fields_dict.msgbtn.$wrapper.empty();
            dialog.fields_dict.msgbtn.$wrapper.html(`<div class="alert alert-danger" role="alert">${r.message.msg}</div>`);
            dialog.fields_dict.otp.df.hidden = 1;
            dialog.fields_dict.otp.refresh();
            dialog.fields_dict.samagra_id.refresh();
            resolve(null);
          }
        }
      });
    });
  }
  async function verifyOtpForSAF(frm, otp, samagra_details, dialog, add_flag2, update_flag2) {
    frappe.call({
      method: "enp_integration.controllers.otp.validate_otp",
      args: {
        purpose: "Samagra",
        otp,
        mobile: samagra_details ? samagra_details.mobileNumber : null
      },
      callback: function(r) {
        if (r.message) {
          if (add_flag2 == true) {
            addOwnerDetails(frm, samagra_details);
            frm.set_value("data_sync_form", "Samagra");
          }
          dialog.hide();
        } else {
          dialog.fields_dict.error_message.$wrapper.html(`<div class="alert alert-danger" role="alert">Invalid OTP, please try again.</div>`);
          dialog.fields_dict.error_message.df.hidden = 0;
          dialog.fields_dict.error_message.refresh();
        }
      }
    });
  }
  trade_license.generate_otp = function(frm, mobile) {
    frappe.call({
      method: "enp_integration.controllers.otp.generate_otp",
      args: {
        purpose: "Partner Verification",
        mobile
      },
      freeze: true,
      freeze_message: "Sending OTP...",
      callback: function(r) {
        if (r.message) {
          frappe.show_alert({ message: r.message, indicator: "green" }, 10);
        } else {
          frappe.show_alert({ message: "OTP not send", indicator: "green" }, 10);
        }
      }
    });
  };
  trade_license.verify_partners_otp = async function(row, otp, mobile, dialog) {
    return new Promise((resolve, reject) => {
      frappe.call({
        method: "enp_integration.controllers.otp.validate_otp",
        args: {
          purpose: "Partner Verification",
          otp,
          mobile
        },
        callback: function(r) {
          if (r.message) {
            dialog.fields_dict.error_message.$wrapper.empty();
            dialog.fields_dict.error_message.df.hidden = 1;
            dialog.fields_dict.error_message.refresh();
            dialog.hide();
            resolve(true);
          } else {
            dialog.fields_dict.error_message.df.hidden = 0;
            dialog.fields_dict.error_message.$wrapper.html(`<div class="alert alert-danger" role="alert">Invalid OTP, please try again.</div>`);
            dialog.fields_dict.error_message.refresh();
            resolve(false);
          }
        },
        error: function() {
          reject(false);
        }
      });
    });
  };
  function addOwnerDetails(frm, samagra_details) {
    frappe.model.set_value(frm.doctype, frm.docname, {
      "applicant_name": samagra_details.Name,
      "email": samagra_details.emailAddress,
      "mobile": samagra_details.mobileNumber,
      "father_name": samagra_details.fatherName,
      "aadhar_id": samagra_details.aadhaarId,
      "samagra_id": samagra_details.MemberID,
      "pin_code": samagra_details.pincode
    });
    frm.reload_doc();
    frm.set_df_property("applicant_name", "read_only", 1);
    if (frm.doc.father_name) {
      frm.set_df_property("father_name", "read_only", 1);
      frm.refresh_field("father_name");
    }
    if (frm.doc.mobile) {
      frm.set_df_property("mobile", "read_only", 1);
      frm.refresh_field("mobile");
    }
  }
  trade_license.set_ward_filter = function(frm, set_field = "ward", ulb_field = "ulb") {
    if (set_field == "firm_ward") {
      property_tax.set_ward_filter(frm, set_field, ulb_field = "ulb");
    } else if (set_field == "ward") {
      property_tax.set_ward_filter(frm, set_field, ulb_field = "applicant_ulb");
    }
  };
  trade_license.set_zone_filter = function(frm, set_field = "zone", ulb_field = "ulb") {
    property_tax.set_zone_filter(frm, set_field, ulb_field);
  };
  trade_license.set_colony_filter = function(frm, set_field = "colony", ulb_field = "ulb") {
    frm.set_query(set_field, function(doc) {
      return {
        query: "property_tax.controllers.queries.get_colony_filter",
        filters: {
          "ulb_city_code": frm.doc[ulb_field],
          "ward": frm.doc.ward
        }
      };
    });
  };
  trade_license.set_active_demand_type_filter = function(frm) {
    frm.fields_dict["demand_type"].grid.get_field("type_id").set_query = function(doc, cdt, cdn) {
      return {
        query: "trade_license.controllers.queries.get_demand_type_filter",
        filters: {
          active: 1
        }
      };
    };
  };
  trade_license.validate_mobile = function(frm) {
    if (frm.doc.mobile) {
      const mobilePattern = /^[0-9]{10}$/;
      if (!mobilePattern.test(frm.doc.mobile)) {
        frappe.throw(__("Invalid mobile number. Please provide a valid mobile number."));
        frm.set_value("mobile", "");
      }
    }
  };
  trade_license.validate_pincode = function(frm) {
    if (frm.doc.pin_code) {
      const mobilePattern = /^[0-9]{6}$/;
      if (!mobilePattern.test(frm.doc.pin_code)) {
        frappe.throw(__("Invalid Pincode number. Please provide a valid Pincode."));
        frm.set_value("pin_code", "");
      }
    }
  };
  trade_license.validate_email = function(frm) {
    if (frm.doc.email) {
      const emailPattern = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
      if (!emailPattern.test(frm.doc.email)) {
        frappe.throw(__("Invalid email address. Please provide a valid email."));
        frm.set_value("email", "");
      }
    }
  };
  trade_license.get_certificate = function(reg_no, language) {
    if (!reg_no) {
      return false;
    }
    const url = frappe.urllib.get_full_url(
      "/api/method/trade_license.trade_license.page.trade_certificate.trade_certificate.generate_certificate_pdf"
    );
    const param = { registration_no: reg_no, language };
    const filename = `certificate_${reg_no}_${language}`;
    get_pdf(param, url, filename);
  };
  function get_pdf(param, url, filename) {
    fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Frappe-CSRF-Token": frappe.csrf_token
      },
      body: JSON.stringify(param)
    }).then((response) => response.blob()).then((blob) => {
      const file_name = `${filename}.pdf`;
      const link = document.createElement("a");
      link.href = window.URL.createObjectURL(blob);
      link.download = file_name;
      link.click();
    }).catch((error) => {
      console.error(__("Error generating PDF:"), error);
    });
  }
  trade_license.show_confirmation_dialog = function(title, message, action_label, callback) {
    let dialog = new frappe.ui.Dialog({
      title: __(title),
      static: true,
      fields: [{
        fieldtype: "HTML",
        options: __(message)
      }],
      primary_action_label: __(action_label),
      primary_action: function() {
        callback();
        dialog.hide();
      },
      secondary_action_label: __("Close"),
      secondary_action: function() {
        dialog.hide();
      }
    });
    dialog.show();
  };
  trade_license.show_completion_dialog = function(title, message, action_label, callback) {
    let dialog = new frappe.ui.Dialog({
      title: __(title),
      static: true,
      fields: [{
        fieldtype: "HTML",
        options: __(message)
      }],
      primary_action_label: __(action_label),
      primary_action: function() {
        callback();
        dialog.hide();
      }
    });
    dialog.show();
  };
  trade_license.save_and_call = function(frm, method, args = {}) {
    return frm.save().then(function() {
      return frm.call({
        method,
        doc: frm.doc,
        args,
        freeze: true,
        freeze_message: __("Updating...")
      });
    });
  };
  trade_license.openGhumastaIdDialogButton = function(frm) {
    $(document).off("click").on("click", "#ghumasta-aadhar-button", function() {
      trade_license.openGhumastaIdDialog(frm, add_flag = true, update_flag = false);
    });
  };
  trade_license.openGhumastaIdDialog = function(frm, method, args = {}) {
    const dialog = new frappe.ui.Dialog({
      title: __("Enter ghumasta ID"),
      static: true,
      fields: [
        {
          label: __("Ghumasta ID"),
          fieldname: "ghumasta_id",
          fieldtype: "Data",
          reqd: 1,
          onchange: function() {
            dialog.fields_dict.msgbtn.$wrapper.empty();
          }
        },
        {
          fieldname: "msgbtn",
          fieldtype: "HTML"
        },
        {
          fieldname: "error_message",
          fieldtype: "HTML",
          options: "",
          hidden: 1
        }
      ],
      primary_action_label: __("Submit"),
      primary_action: async function(values) {
        dialog.set_message(__("Sending OTP...."));
        fetchGhumastaDetails(frm, values.ghumasta_id, dialog).then((result) => {
        });
        dialog.hide();
        dialog.clear_message();
      },
      secondary_action_label: __("Discard"),
      secondary_action: function() {
        dialog.hide();
      }
    });
    dialog.show();
  };
  async function fetchGhumastaDetails(frm, ghumasta_id, dialog) {
    return new Promise((resolve, reject) => {
      frappe.call({
        method: "trade_license.ghumasta.get_details",
        args: {
          ghumasta_no: ghumasta_id
        },
        freeze: true,
        freeze_message: __("Searching..."),
        callback: async function(r) {
          if (r.message == "Invaild Access") {
            trade_license.show_completion_dialog(
              "Notification",
              __("Authentication failed"),
              "Ok",
              () => {
                return;
              }
            );
          }
          if (r.message.Message == "No Records Found") {
            trade_license.show_completion_dialog(
              "Notification",
              __("No Records Found"),
              "Ok",
              () => {
              }
            );
          } else {
            var data = JSON.parse(r.message);
            if (data.dataJson.UserData) {
              await set_ghumasta_details(data.dataJson.UserData, frm);
              dialog.hide();
              resolve(data.dataJson.UserData);
            }
          }
        }
      });
    });
  }
  async function set_ghumasta_details(UserData, frm) {
    frm.set_value("ghumasta_id", UserData[0].AppNo);
    frm.set_value("firm_name", UserData[0].Name);
    frm.set_value("data_sync_form", "Ghumasta");
  }
  trade_license.getRedFlagFieldsAndOpenDialog = function(doctype, docname, correctionRequiredCount, page) {
    frappe.call({
      method: "trade_license.trade_license.page.trade_cash_desk_view.trade_cashdesk.get_red_flagged_fields",
      args: {
        "reference_doctype": doctype,
        "trade_registration_number": docname,
        "ulb_city_code": page.ulb.get_value()
      },
      callback: function(response) {
        const red_flag_fields = response.message;
        if (red_flag_fields && red_flag_fields.length > 0) {
          trade_license.openDataCorrectionDialog(`${doctype} ID`, docname, red_flag_fields, correctionRequiredCount, page);
        }
      },
      error: function(error) {
        frappe.msgprint(__("Failed to fetch red-flag fields."));
      }
    });
  };
  trade_license.openDataCorrectionDialog = function(dialog_main_field_label, dialog_main_field_value, red_flag_fields, correctionRequiredCount, page) {
    const fieldMapping = {
      "ward": "Ward",
      "zone": "Zone",
      "firm_type": "Type of firms",
      "trade_type": "Trade Type"
    };
    const customFieldTypes = ["owner_name", "firm_name"];
    const fieldsWithViewButton = ["owner_name", "firm_name"];
    const fields = [
      { fieldname: "id", label: __(dialog_main_field_label), fieldtype: "Data", default: dialog_main_field_value, read_only: 1, columns: 12 }
    ];
    red_flag_fields.forEach((field) => {
      const link_doctype = fieldMapping[field.field_name] || "";
      const isCustomField = customFieldTypes.includes(field.field_name);
      const uniqueIdentifier = getUniqueIdentifier(field, fieldsWithViewButton);
      fields.push(
        { fieldname: `${uniqueIdentifier}_section`, fieldtype: "Section Break" },
        { fieldname: uniqueIdentifier, label: __("Field"), fieldtype: "Data", default: field.field_name, read_only: 1 },
        { fieldname: `${uniqueIdentifier}_break`, fieldtype: "Column Break" },
        { fieldname: `${uniqueIdentifier}_current`, label: __("Current Value"), fieldtype: "Data", default: field.current_field_name_value ? field.current_field_name_value : field.current_value, read_only: 1 },
        { fieldname: `${uniqueIdentifier}_break`, fieldtype: "Column Break" },
        {
          fieldname: `${uniqueIdentifier}_new`,
          label: __("New Value"),
          fieldtype: isCustomField ? "Data" : "Link",
          options: isCustomField ? void 0 : link_doctype
        }
      );
    });
    const isGarbage = correctionRequiredCount > 0 ? 1 : 0;
    const module = dialog_main_field_label.split(" ")[0];
    const dialog = new frappe.ui.Dialog({
      title: __("Update Garbage Data"),
      static: true,
      fields,
      primary_action_label: __("Update"),
      primary_action: function() {
        let allFieldsValid = true;
        const updates = [];
        red_flag_fields.forEach((field) => {
          const uniqueIdentifier = getUniqueIdentifier(field, fieldsWithViewButton);
          const newValue = dialog.get_value(`${uniqueIdentifier}_new`);
          if (!newValue) {
            allFieldsValid = false;
            frappe.msgprint(__(`Please fill all "New Value" for "${field.field_name}" before updating.`));
            return;
          }
          updates.push({
            "ulb_city_code": field.ulb_city_code,
            "reference_doctype": field.reference_doctype,
            "trade_registration_number": field.trade_registration_number,
            "field_name": field.field_name,
            "old_value": field.current_value,
            "new_value": newValue,
            "trade_child_table_number": field.trade_child_table_number
          });
        });
        function extractDialogData(fields_dict) {
          const dialogData2 = {};
          for (const fieldname in fields_dict) {
            const field = fields_dict[fieldname];
            if (typeof field.get_value === "function") {
              dialogData2[fieldname] = field.get_value();
            } else if (field.value !== void 0) {
              dialogData2[fieldname] = field.value;
            }
          }
          return dialogData2;
        }
        const dialogData = extractDialogData(dialog.fields_dict);
        const data = {
          "updates": updates,
          "dialog_data": dialogData
        };
        if (allFieldsValid) {
          frappe.confirm(__("Are you sure you want to update these fields?"), function() {
            frappe.call({
              method: "trade_license.trade_license.page.trade_cash_desk_view.trade_cashdesk.update_garbage_data",
              args: { data },
              callback: function(response) {
                dialog.hide();
                if (response.message.status === "success") {
                  frappe.msgprint({
                    title: __("Success"),
                    message: __("Garbage data has been updated successfully."),
                    indicator: "green"
                  });
                  setTimeout(function() {
                    location.reload();
                  }, 2e3);
                }
              },
              error: function(error) {
                frappe.msgprint(__("Failed to update fields."));
              }
            });
          });
        }
      },
      secondary_action_label: __("Close"),
      secondary_action: function() {
        dialog.hide();
      }
    });
  };
  function getUniqueIdentifier(field, fieldsWithViewButton) {
    const tradeDetailsFields = fieldsWithViewButton.includes(field.field_name);
    return tradeDetailsFields ? `${field.trade_child_table_number}${field.field_name}` : field.field_name;
  }
})();
//# sourceMappingURL=trade_license.bundle.RZFQF347.js.map
