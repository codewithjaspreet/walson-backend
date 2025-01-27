frappe.ui.form.on('Customer',{

    custom_give_mobile_app_access:function(frm){
        


    frappe.call({
        method: 'prosessed_order.api.give_mobile_app_access',
        args: {
          doc:frm.doc,
        },
    
    });




    }
     
});

