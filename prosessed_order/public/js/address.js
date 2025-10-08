frappe.ui.form.on("Address", {
    refresh: function(frm) {
        // Add custom button
        frm.add_custom_button("Fetch Place ID", async function() {
            const lat = frm.doc.custom_latitude;
            const long = frm.doc.custom_longitude;

            if (!lat || !long) {
                frappe.msgprint({
                    title: __("Missing Data"),
                    message: __("Please enter Latitude and Longitude first."),
                    indicator: "red"
                });
                return;
            }

            frappe.show_progress("Fetching Place ID", 30, 100, "Contacting Google Maps...");

            try {
                const response = await frappe.call({
                    method: "prosessed_order.api.update_place_id",
                    args: {
                        customer_id: frm.doc.name,
                        lat: lat,
                        long: long
                    }
                });

                frappe.hide_progress();

                if (response.message && response.message.status) {
                    const place_id = response.message.place_id;
                    frm.set_value("custom_google_map_link", place_id);
                    frappe.show_alert({
                        message: __("Place ID updated successfully!"),
                        indicator: "green"
                    });
                    frm.save();
                } else {
                    frappe.msgprint({
                        title: __("Error"),
                        message: response.message
                            ? response.message.message
                            : "Could not fetch place ID",
                        indicator: "red"
                    });
                }
            } catch (error) {
                frappe.hide_progress();
                frappe.msgprint({
                    title: __("Error"),
                    message: error.message || "Something went wrong while fetching place ID.",
                    indicator: "red"
                });
            }
        });
    }
});
