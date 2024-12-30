// Copyright (c) 2024, Prosessed and contributors
// For license information, please see license.txt
frappe.query_reports["Item Info report"] = {
    onload: function(report){

    },
	filters: [
		    {
		        fieldname: "item_group",
		        label: __("Item Group"),
		        fieldtype: "Link",
		        options: "Item Group",
		        default: "",
		        reqd: 0  // Set to 1 if you want it to be mandatory
		    },
		    {
		        fieldname: "item_name",
		        label: __("Item Name"),
		        fieldtype: "Data",
		        default: "",
		        reqd: 0  // Set to 1 if you want it to be mandatory
		    },
		    {
		        fieldname: "brand",
		        label: __("Brand"),
		        fieldtype: "Link",
		        options: "Brand",
		        default: "",
		        reqd: 0  // Set to 1 if you want it to be mandatory
		    },
		    {
		        fieldname: "stock_available",
		        label: __("Stock Available"),
		        fieldtype: "Select",
		        options: ["", "Yes", "No"],  // Empty option allows for no filter
		        default: "",
		        reqd: 0  // Set to 1 if you want it to be mandatory
		    }
		],



    get_datatable_options: function(options) {
        // Enable inline editing by setting editable property for specific columns
        options.columns = options.columns.map(column => {
            if (column.fieldname === "buying_price") {
                return Object.assign(column, {
                    editable: true  // Make this column editable
                });
            }

            if (column.fieldname === "selling_price") {
                return Object.assign(column, {
                    editable: true  // Make this column editable
                });
            }


            return column;
        });

        options.getEditor = function(colIndex, rowIndex, value, parent, column, row, data) {
            if (column.editable) {
                let editor = {
                    initValue: function(value) {
                        let input = document.createElement("input");
                        input.type = "text";
                        input.value = value;

                        // Append the input to the parent element
                        parent.innerHTML = "";  // Clear the cell content
                        parent.appendChild(input);

                        input.onchange = function(){

                        	if(column.fieldname == "buying_price"){
                        		let newValue = input.value;
                            	// Call Frappe API to update the buying price
	                            frappe.call({
	                                method: "prosessed_order.prosessed_order.report.item_info_report.item_info_report.update_item_price",
	                                args: {
	                                    name: data.item_code,  // Assuming 'name' is the unique ID of the row
	                                    value: newValue
	                                },
	                                callback: function(response) {
	                                    if (response && response.message.status === "success") {
	                                        frappe.msgprint(__("Item Price updated successfully."));

	                                         window.location.reload();


	                                        // Refresh the report
	                                        // frappe.query_report.refresh();  // Force report reload
	                                        // frappe.query_report.reload();
	                                    } else {
	                                        frappe.msgprint(__("Failed to update Item Price."));
	                                    }
	                                }
	                            });
                        	}

                        	if(column.fieldname == "selling_price"){
                        		let newValue = input.value;
                            	// Call Frappe API to update the buying price
	                            frappe.call({
	                                method: "prosessed_order.prosessed_order.report.item_info_report.item_info_report.update_item_price_selling",
	                                args: {
	                                    name: data.item_code,  // Assuming 'name' is the unique ID of the row
	                                    value: newValue
	                                },
	                                callback: function(response) {
	                                    if (response && response.message.status === "success") {
	                                        frappe.msgprint(__("Item Price updated successfully."));

	                                        window.location.reload();


	                                        // Refresh the report
	                                        // frappe.query_report.refresh();  // Force report reload
	                                        // frappe.query_report.reload();
	                                    } else {
	                                        frappe.msgprint(__("Failed to update Item Price."));
	                                    }
	                                }
	                            });
                        	}


                        };

                        // Automatically focus the input field
                        input.focus();

                        return input;
                    }
                };
                return editor.initValue(value);
            }
        };

        return options;
    }
};


// // Copyright (c) 2024, Prosessed and contributors
// // For license information, please see license.txt
// frappe.query_reports["Item Info report"] = {
//     onload: function(report){

//     },
// 	filters: [
// 		    {
// 		        fieldname: "item_group",
// 		        label: __("Item Group"),
// 		        fieldtype: "Link",
// 		        options: "Item Group",
// 		        default: "",
// 		        reqd: 0  // Set to 1 if you want it to be mandatory
// 		    },
// 		    {
// 		        fieldname: "item_name",
// 		        label: __("Item Name"),
// 		        fieldtype: "Data",
// 		        default: "",
// 		        reqd: 0  // Set to 1 if you want it to be mandatory
// 		    },
// 		    {
// 		        fieldname: "brand",
// 		        label: __("Brand"),
// 		        fieldtype: "Link",
// 		        options: "Brand",
// 		        default: "",
// 		        reqd: 0  // Set to 1 if you want it to be mandatory
// 		    },
// 		    {
// 		        fieldname: "stock_available",
// 		        label: __("Stock Available"),
// 		        fieldtype: "Select",
// 		        options: ["", "Yes", "No"],  // Empty option allows for no filter
// 		        default: "",
// 		        reqd: 0  // Set to 1 if you want it to be mandatory
// 		    }
// 		],



//     get_datatable_options: function(options) {
//         // Enable inline editing by setting editable property for specific columns
//         options.columns = options.columns.map(column => {
//             if (column.fieldname === "buying_price") {
//                 return Object.assign(column, {
//                     editable: true  // Make this column editable
//                 });
//             }

//             if (column.fieldname === "selling_price") {
//                 return Object.assign(column, {
//                     editable: true  // Make this column editable
//                 });
//             }


//             return column;
//         });

//         options.getEditor = function(colIndex, rowIndex, value, parent, column, row, data) {
//             if (column.editable) {
//                 let editor = {
//                     initValue: function(value) {
//                         let input = document.createElement("input");
//                         input.type = "text";
//                         input.value = value;

//                         // Append the input to the parent element
//                         parent.innerHTML = "";  // Clear the cell content
//                         parent.appendChild(input);

//                         input.onchange = function(){

//                         	if(column.fieldname == "buying_price"){
//                         		let newValue = input.value;
//                             	// Call Frappe API to update the buying price
// 	                            frappe.call({
// 	                                method: "prosessed.prosessed.report.item_info_report.item_info_report.update_item_price",
// 	                                args: {
// 	                                    name: data.item_code,  // Assuming 'name' is the unique ID of the row
// 	                                    value: newValue
// 	                                },
// 	                                callback: function(response) {
// 	                                    if (response && response.message.status === "success") {
// 	                                        frappe.msgprint(__("Item Price updated successfully."));

// 	                                         window.location.reload();


// 	                                        // Refresh the report
// 	                                        // frappe.query_report.refresh();  // Force report reload
// 	                                        // frappe.query_report.reload();
// 	                                    } else {
// 	                                        frappe.msgprint(__("Failed to update Item Price."));
// 	                                    }
// 	                                }
// 	                            });
//                         	}

//                         	if(column.fieldname == "selling_price"){
//                         		let newValue = input.value;
//                             	// Call Frappe API to update the buying price
// 	                            frappe.call({
// 	                                method: "prosessed_order.prosessed_order.report.item_info_report.item_info_report.update_item_price_selling",
// 	                                args: {
// 	                                    name: data.item_code,  // Assuming 'name' is the unique ID of the row
// 	                                    value: newValue
// 	                                },
// 	                                callback: function(response) {
// 	                                    if (response && response.message.status === "success") {
// 	                                        frappe.msgprint(__("Item Price updated successfully."));

// 	                                        window.location.reload();


// 	                                        // Refresh the report
// 	                                        // frappe.query_report.refresh();  // Force report reload
// 	                                        // frappe.query_report.reload();
// 	                                    } else {
// 	                                        frappe.msgprint(__("Failed to update Item Price."));
// 	                                    }
// 	                                }
// 	                            });
//                         	}


//                         };

//                         // Automatically focus the input field
//                         input.focus();

//                         return input;
//                     }
//                 };
//                 return editor.initValue(value);
//             }
//         };

//         return options;
//     }
// };
