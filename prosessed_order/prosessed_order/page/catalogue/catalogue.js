
frappe.provide("prosessed_order.pages.catalogue");

frappe.pages["catalogue"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: "Catalogue",
    single_column: true,
  });

  $(frappe.render_template("catalogue")).appendTo(page.body);

  // Initialize filters and items
  prosessed_order.pages.catalogue.load_filters();
  prosessed_order.pages.catalogue.load_items();

  // Event handlers
  $(document).on("click", "#catalogue-apply", function() {
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("click", "#catalogue-clear", function() {
      $("#catalogue-customer, #catalogue-item-group, #catalogue-brand, #catalogue-search, #catalogue-price-list").val("");
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("change", "#show-prices", function() {
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("change", "#show-product-code", function() {
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("change", "#show-stock", function() {
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("click", "#catalogue-refresh", function() {
      prosessed_order.pages.catalogue.load_items();
  });
  $(document).on("click", "#catalogue-generate-pdf", function() {
      prosessed_order.pages.catalogue.generate_pdf();
  });
  $(document).on("click", "#catalogue-print-all", function() {
      prosessed_order.pages.catalogue.print_all_items();
  });

  page.add_action_item(__("Generate PDF"), function() {
      prosessed_order.pages.catalogue.generate_pdf();
  });

  // page.add_action_item(__("Print All Items"), function() {
  //     prosessed_order.pages.catalogue.print_all_items();
  // });
};

prosessed_order.pages.catalogue = {
  load_filters: function() {
    // Item Groups
    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_item_groups",
      callback: function(r) {
        const $sel = $("#catalogue-item-group");
        $sel.empty();  // Clear the dropdown

        // Always add the "All Item Groups" option at the top
        $sel.append(`<option value="">All Item Groups</option>`);
        if (r.message && r.message.length) {
          r.message
            .filter(d => d.name !== "All Item Groups")  // Remove duplicates
            .forEach(d => {
              $sel.append(`<option value="${d.name}">${frappe.utils.escape_html(d.name)}</option>`);
            });
        }
      }
    });

    // Brands
    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_brands",
      callback: function(r) {
        const $sel = $("#catalogue-brand");
        $sel.empty().append(`<option value="">-- Select Brand --</option>`);
        if (r.message && r.message.length) {
          [...new Set(r.message.map(d => d.name))].forEach(name => {
            $sel.append(`<option value="${name}">${frappe.utils.escape_html(name)}</option>`);
          });
        }
      }
    });

    // Price List
    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_price_list",
      callback: function(r) {
        const $sel = $("#catalogue-price-list");
        $sel.empty().append(`<option value="">Select Price List</option>`);
        if (r.message && r.message.length) {
          r.message.forEach(d => {
            $sel.append(`<option value="${frappe.utils.escape_html(d.name)}">${frappe.utils.escape_html(d.name)}</option>`);
          });
        }
      }
    });

    // Customers
    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_customers",
      callback: function(r) {
        const $sel = $("#catalogue-customer");
        $sel.empty().append(`<option value="">Select Customer</option>`);
        if (r.message && r.message.length) {
          r.message.forEach(d => {
            $sel.append(`<option value="${d.name}">${frappe.utils.escape_html(d.customer_name)}</option>`);
          });
        }
      }
    });
  },

  load_items: function() {
    const filters = {
      customer: $("#catalogue-customer").val() || "",
      item_group: $("#catalogue-item-group").val() || "",
      brand: $("#catalogue-brand").val() || "",
      search: $("#catalogue-search").val() || "",
      price_list: $("#catalogue-price-list").val() || "",
      page_length: $("#catalogue-page-length").val() || 999
    };

    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_items",
      args: { filters },
      freeze: true,
      freeze_message: __("Loading Items..."),
      callback: function(r) {
        const $grid = $("#catalogue-grid");
        $grid.empty();

        const showPrices = $("#show-prices").is(":checked");
        const showproductcode = $("#show-product-code").is(":checked");
        const showstockqty = $("#show-stock").is(":checked");

        if (r.message && r.message.group_tree && r.message.group_tree.length) {
          function render_group(group, level) {
            const tag = level === 1 ? "h2" : "h3";
            $grid.append(`<${tag} class="item-group-headline">${frappe.utils.escape_html(group.name)}</${tag}>`);

            const items = group.items || [];
            for (let i = 0; i < items.length; i += 6) {
              const rowItems = items.slice(i, i + 6);
              let rowHTML = '<div class="catalogue-row">';
              rowItems.forEach(item => {
                const image_url = item.image ? item.image : "/assets/prosessed_order/img/no-image.png";
                rowHTML += `
                  <div class="catalogue-card">
                    <div class="content">
                      <div class="title">${frappe.utils.escape_html(item.item_name)}</div>
                      <div class="image"><img src="${image_url}" alt="${item.item_name}" /></div>
                      <div class="subtitle">${frappe.utils.escape_html(item.brand || '')}</div>
                      ${showproductcode ? `<div class="item-code">${frappe.utils.escape_html(item.item_code)}</div>` : ''}
                      ${showPrices ? `<div class="price">Price : ${item.price ? item.price : ''}</div>` : ''}
                      ${showstockqty ? `<div class="stock_qty">Stock Qty : ${item.stock_qty ? frappe.utils.escape_html(item.stock_qty.toString()) : '0'}</div>` : ''}
                    </div>
                  </div>`;
              });
              rowHTML += '</div>';
              $grid.append(rowHTML);
            }

            group.children.forEach(child => render_group(child, level + 1));
          }

          r.message.group_tree.forEach(group => render_group(group, 1));
        } else {
          $grid.append(`<div class="alert alert-warning">No items found.</div>`);
        }
      }
    });
  },

  // === Print current page (Generate PDF) ===
  generate_pdf: function() {
    const filters = {
        customer: $("#catalogue-customer").val() || "",
        item_group: $("#catalogue-item-group").val() || "",
        brand: $("#catalogue-brand").val() || "",
        search: $("#catalogue-search").val() || "",
        price_list: $("#catalogue-price-list").val() || "",
        page_length: 0  // Always fetch all items for PDF generation
    };

    // Read checkboxes
    const show_prices = $("#show-prices").is(":checked");
    const show_stock = $("#show-stock").is(":checked");
    const show_item_code = $("#show-product-code").is(":checked");

    // Show initial popup
    frappe.show_alert(__("PDF is getting generated in background..."), 3);
    
    // Create a floating progress indicator
    let progressDiv = $(`
        <div id="pdf-progress" style="
            position: fixed; 
            top: 20px; 
            right: 20px; 
            background: #fff; 
            border: 2px solid #5e64ff; 
            border-radius: 8px; 
            padding: 15px; 
            box-shadow: 0 4px 12px rgba(0,0,0,0.15); 
            z-index: 9999;
            min-width: 250px;
        ">
            <div style="display: flex; align-items: center; margin-bottom: 10px; justify-content: space-between;">
                <div style="display: flex; align-items: center;">
                    <div class="spinner-border spinner-border-sm text-primary" style="margin-right: 10px;"></div>
                    <strong>Generating PDF...</strong>
                </div>
                <button type="button" class="close" onclick="$('#pdf-progress').remove(); clearTimeout(timeoutId);" style="background: none; border: none; font-size: 18px; cursor: pointer; color: #666;">&times;</button>
            </div>
            <div style="font-size: 12px; color: #666;">
                This may take a few moments. You can continue working.
            </div>
        </div>
    `);
    
    $('body').append(progressDiv);
    
    // Set a timeout to show a message if PDF generation takes too long
    let timeoutId = setTimeout(function() {
        if ($('#pdf-progress').length) {
            $('#pdf-progress').find('div:last').html('PDF generation is taking longer than expected. Please wait...');
        }
    }, 30000); // 30 seconds

    frappe.call({
        method: "prosessed_order.prosessed_order.page.catalogue.catalogue.generate_catalogue_pdf_background",
        args: { 
            filters: filters,
            show_prices: show_prices,
            show_stock: show_stock,
            show_item_code: show_item_code
        },
        freeze: false,
        callback: function(r) {
            // Clear the timeout
            clearTimeout(timeoutId);
            // Remove the progress indicator
            $('#pdf-progress').remove();
            
            console.log("PDF generation response:", r);
            
            if (r.message && r.message.success) {
                // Show success popup for background job start
                frappe.show_alert(__("PDF generation started in background!"), 3);
                
                // Start checking job status periodically
                prosessed_order.pages.catalogue.check_job_status(r.message.job_id);
                
            } else {
                // Show error popup
                const error_msg = r.message ? r.message.message : __("PDF generation failed");
                frappe.show_alert(error_msg, 5, 'red');
                
                frappe.msgprint({
                    title: __("Error"),
                    message: error_msg,
                    indicator: 'red'
                });
            }
        },
        error: function(xhr, status, error) {
            // Clear the timeout
            clearTimeout(timeoutId);
            // Remove the progress indicator on error
            $('#pdf-progress').remove();
            
            // Show error message
            frappe.show_alert(__("PDF generation failed. Please try again."), 5, 'red');
            
            frappe.msgprint({
                title: __("Error"),
                message: __("PDF generation failed. Please try again."),
                indicator: 'red'
            });
        }
    });
  },

    // === Check Background Job Status ===
  check_job_status: function(job_id) {
    console.log("Starting job status check for:", job_id);
    
    // Check job status every 3 seconds
    let checkInterval = setInterval(function() {
      console.log("Checking job status...");
      
      frappe.call({
        method: "prosessed_order.prosessed_order.page.catalogue.catalogue.check_job_status",
        args: { job_id: job_id },
        callback: function(r) {
          console.log("Job status response:", r);
          
          if (r.message && r.message.success && r.message.status) {
            console.log("Job status:", r.message.status);
            
            if (r.message.status === "Completed") {
              console.log("Job completed, clearing interval");
              clearInterval(checkInterval);
              
              // Show success message
              frappe.show_alert(__("PDF generation completed successfully!"), 5);
              
              // Try to automatically download the PDF
              prosessed_order.pages.catalogue.download_generated_pdf(job_id);
              
            } else if (r.message.status === "Failed") {
              console.log("Job failed, clearing interval");
              clearInterval(checkInterval);
              
              // Show error message
              frappe.show_alert(__("PDF generation failed!"), 5, 'red');
              
              frappe.msgprint({
                title: __("PDF Generation Failed"),
                message: __("The PDF generation job failed. Please check the Background Jobs for error details and try again."),
                indicator: 'blue'
              });
            }
          } else {
            console.log("No status found in response:", r.message);
          }
        },
        error: function(xhr, status, error) {
          console.log("Error checking job status:", error);
          // If we can't check status, stop checking
          clearInterval(checkInterval);
          
          // Show error message
          frappe.show_alert(__("Error checking PDF generation status. Please check Background Jobs manually."), 5, 'red');
        }
      });
    }, 3000); // Check every 3 seconds
    
    // Also add a timeout to stop checking after 2 minutes (faster response)
    setTimeout(function() {
      console.log("Timeout reached, clearing interval");
      clearInterval(checkInterval);
      
      // Show timeout message
      frappe.show_alert(__("PDF generation is taking longer than expected. Please check Background Jobs for status."), 5, 'orange');
    }, 120000); // 2 minutes
  },

  // === Download Generated PDF ===
  download_generated_pdf: function(job_id) {
    // Get the job details to find the generated file
    frappe.call({
      method: "prosessed_order.prosessed_order.page.catalogue.catalogue.check_job_status",
      args: { job_id: job_id },
      callback: function(r) {
        if (r.message && r.message.result) {
          try {
            const result = JSON.parse(r.message.result);
            if (result && result.file_url) {
              // Automatically download the PDF
              const link = document.createElement('a');
              link.href = result.file_url;
              link.download = result.filename || 'catalogue.pdf';
              link.target = '_blank';
              document.body.appendChild(link);
              link.click();
              document.body.removeChild(link);
              

              
              // Show success message
              frappe.msgprint({
                title: __("PDF Downloaded Successfully!"),
                message: __("Your PDF catalogue has been automatically downloaded to your computer."),
                indicator: 'green'
              });
            } else {
              // Fallback: show file location
              show_file_location_message();
            }
          } catch (e) {
            // Fallback: show file location
            show_file_location_message();
          }
        } else {
          // Fallback: show file location
          show_file_location_message();
        }
      },
      error: function() {
        // Fallback: show file location
        show_file_location_message();
      }
    });
  },

  // === Show File Location Message ===
  show_file_location_message: function() {
    frappe.msgprint({
      title: __("PDF Ready for Download"),
      message: __("Your PDF catalogue has been generated successfully!<br><br>To download the PDF:<br>1. Go to Files in Frappe<br>2. Look for a file named 'catalogue_YYYYMMDD_HHMMSS.pdf'<br>3. Click on the file to download<br><br>Or check the Background Jobs for the file path."),
      indicator: 'green',
      primary_action: {
        label: __("Open Files"),
        action: function() {
          frappe.set_route("List", "File");
        }
      }
    });
  },


  // === Print ALL items ===
  print_all_items: function() {
    const filters = {
        customer: $("#catalogue-customer").val() || "",
        item_group: $("#catalogue-item-group").val() || "",
        brand: $("#catalogue-brand").val() || "",
        search: $("#catalogue-search").val() || "",
        price_list: $("#catalogue-price-list").val() || "",
        page_length: 0 // fetch all
    };

    //  Read checkboxes
    const show_prices = $("#show-prices").is(":checked");
    const show_stock = $("#show-stock").is(":checked");
    const show_item_code = $("#show-product-code").is(":checked");

    frappe.call({
        method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_items",
        args: { filters },
        freeze: true,
        freeze_message: __("Loading all items..."),
        callback: function(r) {
        if (r.message && r.message.group_tree) {
            let html = `
            <div class="header">
                <img src="${window.location.origin}/files/company_logo.png" alt="Company Logo" />
                <h1>Fresh Deals</h1>
            </div>
            `;
            let itemCount = 0;

            function render_group(group) {
            html += `<h2 class="group-title">${frappe.utils.escape_html(group.name)}</h2>`;
            (group.items || []).forEach(item => {
                if (itemCount % 9 === 0) {
                if (itemCount > 0) {
                    html += `<div class="catalogue-page"></div>`;
                }
                html += `<div class="catalogue-page">`;
                }

                // ✅ fix for image paths
                let image_url = item.image?.trim()
                  ? (item.image.startsWith("http") ? item.image : `${window.location.origin}${item.image.startsWith("/") ? "" : "/"}${item.image}`)
                  : `${window.location.origin}/assets/prosessed_order/img/no-image.png`;

                html += `
                <div class="catalogue-card">
                    <img src="${image_url}" alt="${frappe.utils.escape_html(item.item_name)}" 
                        onerror="this.src='${window.location.origin}/assets/prosessed_order/img/no-image.png'" />
                    <div class="title">${frappe.utils.escape_html(item.item_name)}</div>
                    <div class="subtitle">${frappe.utils.escape_html(item.brand || "")}</div>
                    ${show_prices ? `<div class="price">${item.price ? `${parseFloat(item.price).toFixed(2)}` : "0.00"}</div>` : ""}
                    ${show_item_code ? `<div class="item-code">${frappe.utils.escape_html(item.item_code || "")}</div>` : ""}
                    ${show_stock ? `<div class="stock_qty">Stock: ${item.stock_qty || 0}</div>` : ""}
                </div>
                `;

                itemCount++;
            });

            group.children.forEach(child => render_group(child));
            }

            r.message.group_tree.forEach(g => render_group(g));
            html += `</div>`;

            const win = window.open("", "", "width=900,height=650");
            win.document.write(`
            <html>
            <head>
                <title>Full Catalogue</title>
                <style>
                    @page { size: A4; margin: 12mm; }
                    body { font-family: Arial, sans-serif; color: #333; margin: 0; padding: 0; }

                    .header { text-align: center; margin-bottom: 20px; }
                    .header h1 { color: #d32f2f; margin: 10px 0; font-size: 24px; }
                    .header img { width: 100px; height: auto; }

                    .group-title { 
                        color: #d32f2f; 
                        font-size: 16px; 
                        font-weight: bold; 
                        margin: 20px 0 10px 0; 
                        border-bottom: 2px solid #d32f2f; 
                        padding-bottom: 5px;
                        display: block;  
                        width: 100%;      
                    }

                    .catalogue-page { 
                        position: relative;   /* ✅ allow ::before watermark */
                        display: flex; 
                        flex-wrap: wrap; 
                        justify-content: flex-start; 
                        gap: 10px; 
                        z-index: 1;
                        background: #fff;
                        min-height: 1000px;   /* ✅ force A4 height so watermark always shows */
                        page-break-after: always; /* ✅ each page always breaks properly */
                    }
                    .catalogue-page::before {
                          content: "";
                          position: absolute;
                          top: 50%;
                          left: 50%;
                          width: 300px;
                          height: 300px;
                          background-image: url("${window.location.origin}/assets/prosessed_order/img/Prosessed Logo.png");
                          background-repeat: no-repeat;
                          background-position: center;
                          background-size: contain;
                          opacity: 0.3;  /* darker watermark */
                          transform: translate(-50%, -50%);
                          pointer-events: none;
                          z-index: 10;   /* ✅ higher than cards */
                    }

                    .catalogue-card { 
                        width: 30%; 
                        border: 1.5px solid #d32f2f; 
                        border-radius: 8px; 
                        padding: 8px; 
                        margin-bottom: 12px; 
                        background: #fff; 
                        text-align: center; 
                        box-sizing: border-box; 
                        min-height: 200px; 
                        position: relative;
                        z-index: 1; /* ✅ keep above watermark */
                    }

                    .catalogue-card img { width: 100%; height: 90px; object-fit: contain; margin-bottom: 6px; border-radius: 4px; }
                    .title { font-weight: bold; font-size: 12px; margin-bottom: 3px; line-height: 1.2; }
                    .subtitle { font-size: 10px; color: #666; margin-bottom: 3px; }
                    .price { font-size: 13px; font-weight: bold; color: #fff; background: #d32f2f; padding: 3px 6px; border-radius: 4px; display: inline-block; margin-bottom: 2px; }
                    .item-code { font-size: 9px; color: #888; }
                    .stock_qty { font-size: 9px; color: #444; }
                </style>
            </head>
            <body>
                ${html}
            </body>
            </html>


            `);
            win.document.close();
            win.focus();
            // Wait until all images are loaded before printing
            const images = win.document.images;
            let loadedImages = 0;

            if (images.length === 0) {
                win.print();
            } else {
                for (let img of images) {
                    img.onload = img.onerror = () => {
                        loadedImages++;
                        if (loadedImages === images.length) {
                            win.print();
                        }
                    };
                }
            }
          }
        }
    });
    },
    
    // === Cleanup All Progress Indicators ===
    cleanup_all_indicators: function() {
        // Remove all progress indicators
        $('#pdf-progress').remove();
        console.log("Progress indicators cleaned up");
    }
};