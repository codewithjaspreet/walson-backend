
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

  page.add_action_item(__("Print All Items"), function() {
      prosessed_order.pages.catalogue.print_all_items();
  });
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
        page_length: $("#catalogue-page-length").val() || 16
    };

    //  Read checkboxes
    const show_prices = $("#show-prices").is(":checked");
    const show_stock = $("#show-stock").is(":checked");
    const show_item_code = $("#show-product-code").is(":checked");

    frappe.call({
        method: "prosessed_order.prosessed_order.page.catalogue.catalogue.get_items",
        args: { filters },
        freeze: true,
        freeze_message: __("Preparing print..."),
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
                            if (itemCount > 0) html += `</div><div class="page-break"></div>`;
                            html += `<div class="catalogue-page">`;
                        }

                        // ✅ fix for image paths with fallback
                        let image_url = "";
                        if (item.image) {
                            image_url = item.image.startsWith("http") ? item.image : window.location.origin + item.image;
                        } else {
                            image_url = window.location.origin + "/assets/prosessed_order/img/no-image.png";
                        }

                        const price_display = item.price ? `₹ ${parseFloat(item.price).toFixed(2)}` : "₹ 0.00";

                        html += `
                            <div class="catalogue-card">
                                <img src="${image_url}" alt="${frappe.utils.escape_html(item.item_name)}"
                                    onerror="this.src='${window.location.origin}/assets/prosessed_order/img/no-image.png'" />
                                <div class="title">${frappe.utils.escape_html(item.item_name)}</div>
                                <div class="subtitle">${frappe.utils.escape_html(item.brand || "")}</div>
                                ${show_prices ? `<div class="price">${item.price ? `₹ ${parseFloat(item.price).toFixed(2)}` : "₹ 0.00"}</div>` : ""}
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
                            <title>Catalogue</title>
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
                                    position: relative; 
                                    display: flex; 
                                    flex-wrap: wrap; 
                                    justify-content: flex-start; 
                                    gap: 10px; 
                                    z-index: 1;
                                    background: #ffffffff;
                                    min-height: 900px; /* ensures watermark fits on A4 */
                                }
                                .catalogue-page::before {
                                    content: "";
                                    position: absolute;
                                    top: 0;
                                    left: 0;
                                    width: 100%;
                                    height: 100%;
                                    background-image: url("${window.location.origin}/assets/prosessed_order/img/Prosessed Logo.png");
                                    background-repeat: no-repeat;
                                    background-position: center center;
                                    background-size: 300px auto; /* adjust size */
                                    opacity: 0.3; /* dark for testing */
                                    pointer-events: none;
                                    z-index: 0;
                                }

                                .catalogue-card { 
                                    width: 30%; 
                                    border: 1.5px solid #d32f2f; 
                                    border-radius: 8px; 
                                    padding: 8px; 
                                    margin-bottom: 8px; 
                                    background: #fff; 
                                    text-align: center; 
                                    box-sizing: border-box; 
                                    min-height: 100px; 
                                    position: relative;
                                    z-index: 1;
                                }
                                .catalogue-card img { width: 100%; height: 90px; object-fit: contain; margin-bottom: 6px; border-radius: 4px; }
                                .title { font-weight: bold; font-size: 12px; margin-bottom: 3px; line-height: 1.2; }
                                .subtitle { font-size: 10px; color: #666; margin-bottom: 3px; }
                                .price { font-size: 13px; font-weight: bold; color: #fff; background: #d32f2f; padding: 3px 6px; border-radius: 4px; display: inline-block; margin-bottom: 2px; }
                                .item-code { font-size: 9px; color: #888; }
                                .stock_qty { font-size: 9px; color: #444; }
                                .page-break { page-break-after: always; }
                            </style>
                        </head>
                        <body>${html}</body>
                    </html>
                `);

                win.document.close();
                win.focus();
                win.print();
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
    }
};