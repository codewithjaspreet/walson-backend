frappe.listview_settings['Address'] = {
    onload(listview) {
    
        // -----------------------
        // 2️⃣ Bulk Sync Geolocation Button for fetching
        // -----------------------
        listview.page.add_button('Bulk Sync Geolocation', async function() {
            frappe.confirm(
                __("This will call Google Maps API for all addresses. Continue?"),
                async () => {
                    frappe.show_progress("Bulk Syncing", 10, 100, "Fetching geolocations...");

                    try {
                        const response = await frappe.call({
                            method: "prosessed_order.api.start_bulk_sync_address_geolocation"
                        });

                        frappe.hide_progress();

                        frappe.msgprint({
                            title: __("Geolocation Sync Completed"),
                            message: response.message || "Geolocation sync finished.",
                            indicator: "green"
                        });

                        listview.refresh();
                    } catch (error) {
                        frappe.hide_progress();
                        frappe.msgprint({
                            title: __("Error"),
                            message: error.message || "Something went wrong while syncing geolocations.",
                            indicator: "red"
                        });
                    }
                }
            );
        });
    }
};
