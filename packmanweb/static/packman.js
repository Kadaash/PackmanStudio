var CLIPBOARD = null;
var nb_operations = 0;
var active_operations = 0;

$.fn.exists = function () {
    return this.length !== 0;
}

function get_title_path(node) {
    if (node.parent.isRootNode())
        return '/';
    var path = node.getPath(true);
    path = path.substring(path.indexOf("/") + 1);
    return path;
}

function get_title_paths(nodes) {
    var paths = [];
    for (var i = 0; i < nodes.length; i++)
        paths.push(get_title_path(nodes[i]));
    return paths;
}

function update_operations_info(data) {
    nb_operations = data.nb_operations;
    active_operations = data.active_operations;
    update_toolbar();
}
function get_operations_info() {
    $.get({
        url: "get_operation_info/" + get_current_filename(),
        success: update_operations_info,
     });
}

function get_color_title(node) {
   var html = '<span class="nodelink small ' + node.data.type.toLowerCase() +'" data-nodekey="' + node.key + '">' + node.title + '</span>';
   return html;
}

function get_current_filename(catalog_name="catalog") {
    var val = $("#"+catalog_name+" button span").data('filename');
    if (!val)
        return null;
    else
        return val.split(" ")[0];
}

function get_current_platform(catalog_name="catalog") {
    var val = $("#"+catalog_name+" button span").data('platform');
    if (!val)
        return null;
    else
        return val.split(" ")[0];
}

function get_current_signer() {
    var val = $("#signer-button").data('signer');
    return val;
}

function get_signer_text(signername) {
    var val = $(`#signer ul li [data-signer=${signername}]`).text();
    return val;
}

function current_is_project() {
    var val = $("#catalog button span").data('edit');
    return val;
}

function toast_error(error_message) {
    var toast = new bootstrap.Toast($('#liveToast'));
    $('#toast-body').text(error_message);
    toast.show();
}

function dragEnter(targetNode, data) {
    if (!data.otherNode)
        return false;
    var stype = "";
    stype = data.otherNode.data.type;
    var ttype = targetNode.data.type;
    var allowed = [];
    if (ttype == 'Dlfile')
    {
        if (!['Package', 'DlfileMeta'].includes(stype))
            allowed.push('over');
    }
    else if (ttype == 'DlfileMeta')
    {
        if (!['Package', 'DlfileMeta'].includes(stype))
            allowed.push('before', 'after');
    }
    else if (['BundleInfo', 'ChangesetData'].includes(ttype) )
    {
        if ( ['BundleInfo', 'ChangesetData'].includes(stype) )
            allowed.push('before', 'after');
    }
    else if (ttype == 'Bundle')
    {
        if (stype == 'Bundle')
            allowed.push('before', 'after');
        if (['Package', 'Signature'].includes(stype))
            allowed.push('over');
    }
    else if (['Package', 'Dir'].includes(ttype))
    {
        if (['File', 'Dir', 'Symlink'].includes(stype))
            allowed.push('over');
    }
    return allowed;
}

function do_export() {
    $("#mainmodal-body").html($('#pleasewait').html());
    $("#mainmodal-title").html("<h4>Exporting</h4>");
    var filename = get_current_filename();
    var exporttype = $(this).data("exporttype");

    $("#mainmodal").on('shown.bs.modal', function (event) {
        $.get({
            url: "export/"+filename+"/"+exporttype,
            xhrFields: { responseType: 'blob' },
            success: function (result) {
                var a = document.createElement('a');
                var url = window.URL.createObjectURL(result);
                a.href = url;
                a.download = filename;
                document.body.append(a);
                $("#mainmodal").off();
                $("#mainmodal").modal('hide');
                a.click();
                a.remove();
                window.URL.revokeObjectURL(url);
            },
            error: function (result) {
                $("#mainmodal").off();
                $("#mainmodal").modal('hide');
                toast_error("Error during export");
            }
        });
    });
    $("#mainmodal").modal('show');
}

function update_toolbar() {
    var hide_on_empty_catalog = "#validate,#export,#catalog,#catalogremove,#createproject,#searchgroup";
    var disable_on_project = "#createproject";
    var show_on_project = "#undoredo,#modify,#signer";
    var platform = get_current_platform();
    if (platform=='vos3')
    {
        $('.vos12').addClass("d-none");
        $('.vos3').removeClass("d-none");
    }
    else
    {
        $('.vos3').addClass("d-none");
        $('.vos12').removeClass("d-none");
    }
    $(hide_on_empty_catalog).removeClass("d-none");
    $(disable_on_project).prop('disabled', false);
    $(show_on_project).removeClass("d-none");
    $("#toolbar").removeClass("d-none");
    if ($('#catalog-list li').length == 0)
        $(hide_on_empty_catalog).addClass("d-none");
    if (current_is_project())
    {
        $(disable_on_project).prop('disabled', true);
        $("#redo").prop('disabled', active_operations == nb_operations);
        $("#undo").prop('disabled', active_operations == 0);
    }
    else
    {
        $(show_on_project).addClass("d-none");
    }
}

function catalog_changed(catalog_name) {
    var filename = get_current_filename(catalog_name);
    if (catalog_name == "catalog")
    {
        if (filename)
            get_operations_info();
        else
            update_toolbar();
        $("#mainmodal").modal('hide');
        start_main_tree();
    }
    else if (catalog_name == "catalog2")
    {
        start_second_tree();
    }
}

function remove_current() {
    if (get_current_filename() != null) {
        $.ajax({
             type: "DELETE",
             url: "remove/"+get_current_filename(),
             success: function() {
                        update_catalog("catalog");
                    }
         });
    }
}
function start_upload() {
    var file = $("#ingredient_file")[0].files[0];
    $.get({
        url: "checkname/" + file.name,
        dataType: "json",
        contentType: "application/json; charset=utf-8",
        success: function(result) {
                    if (result.success)
                    {
                        var upload = new Upload(file);
                        upload.secure_filename = result.secure_filename;
                        upload.doUpload();
                    }
                    else
                        toast_error(result.message);
                }
     });
}
function add_to_catalog() {
  $.get({
     url: "uploadform",
     success: function(data) {
                    $("#mainmodal-body").html(data);
                    $("#mainmodal-title").html("<h3>Add to catalog</h3>");
                    $("#mainmodal").modal('show');
                    $("#ingredient_file").change(function (e) { $("#upload").prop('disabled', false); });
                    $("#upload").click(function(e) {
                        start_upload();
                    });
              }
     });
}
function add_from_disk_form() {
    $.get({
       url: "addfromdiskform",
       success: function(data) {
                    $("#mainmodal-body").html(data);
                    $("#mainmodal-title").html("<h3>Add from disk</h3>");
                    $("#mainmodal").modal('show');
                    $("#ingredient_file").change(function (e) { $("#addfromdisk").prop('disabled', false); });
                    $("#addfromdisk").click(function(e) {
                        var file = $("#ingredient_file")[0].files[0];
                        var tree = $.ui.fancytree.getTree("#tree");
                        var node_path = get_title_path(tree.getActiveNode());
                        var formdata = new FormData();
                        formdata.append("file", file);
                        $.post({
                            url: "/add/"+get_current_filename()+ "/" + node_path,
                            success: function(result) {
                                    if (result.success)
                                    {
                                        $("#mainmodal").modal('hide');
                                        do_effects(result.effects);
                                        update_operations_info(result);
                                        update_viewcontent();
                                    }
                                    else
                                        toast_error(result.message);
                                },
                            data: formdata,
                            contentType: false,
                            processData: false,
                        });
                    });
                }
    });
}

function ugpermsform() {
    $.get({
       url: "ugpermsform",
       success: function(data) {
                    $("#mainmodal-body").html(data);
                    $("#mainmodal-title").html("<h3>Change permissions</h3>");
                    var tree = $.ui.fancytree.getTree("#tree");
                    var node = tree.getActiveNode();
                    var strmode = node.data['mode'];
                    // setup current mode
                    $("input[name='u_r'").prop('checked', strmode[0]!='-');
                    $("input[name='u_w'").prop('checked', strmode[1]!='-');
                    $("input[name='u_x'").prop('checked', strmode[2]!='-');
                    $("input[name='g_r'").prop('checked', strmode[3]!='-');
                    $("input[name='g_w'").prop('checked', strmode[4]!='-');
                    $("input[name='g_x'").prop('checked', strmode[5]!='-');
                    $("input[name='o_r'").prop('checked', strmode[6]!='-');
                    $("input[name='o_w'").prop('checked', strmode[7]!='-');
                    $("input[name='o_x'").prop('checked', strmode[8]!='-');
                    $("#perms-set").click(function() {
                        var strnewmode = ''
                        strnewmode = strnewmode + ($("input[name='u_r'").is(':checked')? 'r' : '-');
                        strnewmode = strnewmode + ($("input[name='u_w'").is(':checked')? 'w' : '-');
                        strnewmode = strnewmode + ($("input[name='u_x'").is(':checked')? 'x' : '-');
                        strnewmode = strnewmode + ($("input[name='g_r'").is(':checked')? 'r' : '-');
                        strnewmode = strnewmode + ($("input[name='g_w'").is(':checked')? 'w' : '-');
                        strnewmode = strnewmode + ($("input[name='g_x'").is(':checked')? 'x' : '-');
                        strnewmode = strnewmode + ($("input[name='o_r'").is(':checked')? 'r' : '-');
                        strnewmode = strnewmode + ($("input[name='o_w'").is(':checked')? 'w' : '-');
                        strnewmode = strnewmode + ($("input[name='o_x'").is(':checked')? 'x' : '-');
                        chmod(node, strnewmode);
                        $("#mainmodal").off();
                        $("#mainmodal").modal("hide");
                    });
                    $("#mainmodal").modal('show');
                }
    });
}

function create_project() {
    var newname = $("#newproject-name").val();
    $('#newproject-spinner').removeClass('d-none');
    $('#newproject-text').text("Creating...");
    $.post({
        url: "createproject/" + $('#newproject-name').data('src')+ '/' + newname,
        dataType: "json",
        contentType: "application/json; charset=utf-8",
        success: function(result) {
                    if (result.success)
                    {
                        $("#mainmodal").modal("hide");
                        update_catalog("catalog", newname);
                    }
                    else
                    {
                        $('#newproject-spinner').addClass('d-none');
                        $('#newproject-text').text("Create");
                        toast_error(result.message);
                    }
                }
     });
}

function create_project_name() {
    $("#mainmodal-title").html("<h4>New project</h4>");
    $.get({
         url: "projectnameform/"+get_current_filename(),
         success: function(data) {
                    $("#mainmodal-body").html(data);
                    $("#mainmodal").modal("show");
                    $("#newproject-form").submit(function(e) {
                            e.preventDefault();
                            create_project();
                    });
         }
    });
}

function editrawcontent() {
    $("#mainmodal-body").html('<textarea class="form-control" id="newrawcontent" rows="25"></textarea>');
    $("#newrawcontent").text($("#rawcontent").text());
    $("#mainmodal-title").html('<h3 id="newrawcontenttitle">Modify '+ $("#rawcontenttitle").text() + '</h3>');
    $("#newrawcontenttitle").append('<button id="savenewcontent" type="button" class="btn btn-secondary btn-sm text-nowrap" data-bs-toggle="tooltip" title="Save"><i class="fs-6 bi bi-box-arrow-down"></i></button>');
    $("#mainmodal").modal('show');
    $("#savenewcontent").click(function(e) {
        $.post({
            url: "setcontent/" + get_current_filename() + "/" + $("#rawcontent").data('nodepath'),
            dataType: "text",
            contentType: "application/text; charset=utf-8",
            data: $("#newrawcontent").val(),
            success: function(result) {                
                $("#mainmodal").modal("hide");
                update_viewcontent();
            }
        });
    });
}

function apply_signer_users() {
    var allowed_users = [];
    $("#signerusers-form .checkbox:checked").each(function() {
            allowed_users.push($(this).val());
        });
    $.post({
        url: "setsignerusers/"+get_current_filename(),
        dataType: "json",
        contentType: "application/json; charset=utf-8",
        data: JSON.stringify(allowed_users),
        success: function(result) { $("#mainmodal").modal("hide"); }
    });
}

function signer_users() {
    $("#mainmodal-title").html("<h4>Users for "+get_signer_text(get_current_signer())+"</h4>");
    $.get({
         url: "signerusersform/"+get_current_filename(),
         success: function(data) {
                    $("#mainmodal-body").html(data);
                    $("#mainmodal").modal("show");
                    $(".checkbox-all").change( function() {
                            $(this).parent().parent().find(".checkbox").prop('checked',this.checked);
                        }
                    );
                    $(".checkbox").change( function() {
                            var gparentsel = $(this).parent().parent();
                            var allchecked = (gparentsel.find('.checkbox').length == gparentsel.find('.checkbox:checked').length);
                            gparentsel.find('.checkbox-all').prop('checked', allchecked);
                        }
                    );
                    $("#signerusers-form").submit(function(e) {
                            e.preventDefault();
                            apply_signer_users();
                        });
              }
     });
}

function update_viewcontent() {
    // skip if secondary tree is present
    if ($("#tree2").exists())
        return;
    $("#viewcontent").empty();
    var tree = $.ui.fancytree.getTree("#tree");
    var node = tree.getActiveNode();
    if (!node)
        return;
    var url = "viewcontent/" + get_current_filename();
    if (node.getLevel() > 1)
        url += '/' + encodeURIComponent(get_title_path(node));
    $.get({
            url: url,
            success: function(content) {
                $("#viewcontent").html(content);
                if (current_is_project())
                {
                    $("#editrawcontent").removeClass('d-none');
                    $("#editrawcontent").click(editrawcontent);
                }
            },
        });
}

function show_catalog2() {
    $("#viewcontent").empty();
    $.get({
            url: "secondarytree/" + get_current_filename(),
            success: function(content) {
                        $("#viewcontent").html(content);
                        $("#catalog2-close").click(function() {
                                stop_second_tree();
                                $("#viewcontent").empty();
                            })
                        update_catalog("catalog2", null, false);
                    },
        });
}

function catalog_entry_html(entry) {
    var type = entry.type;
    var type_lower = type.toLowerCase();
    var platform = entry.platform;
    var platform_lower = platform.toLowerCase();
    var l = "";
    l+= `<span data-platform="${platform}" data-filename="${entry.name}" data-edit="${entry.edit}">`;
    l+= `<span class="cartouche-fixed bg-${type_lower}">`;
    l+= `${type}</span> <span class="cartouche-sm bg-${platform_lower}">${platform}</span> ${entry.name}`;
    if (entry.edit)
        l+= ' <i class="fs-6 bi bi-pen-fill"></i>';
    l+= `</span>`;
    return l;
}

function update_catalog(catalog_name, filename_selected=null, include_edit=true) {
      var sel_catalog_button = `#${catalog_name} button`;
      var sel_catalog_list = `#${catalog_name}-list`;
      $.get({
         url: "catalog",
         success: function(catalog) {
            $(sel_catalog_button).empty();
            $(sel_catalog_list).empty();
            if (catalog.length == 0)
            {
                catalog_changed(catalog_name);
                return;
            }
            var l = "";
            for (var i=0;i<catalog.length;i++)
            {
                if (catalog[i].edit && !include_edit)
                    continue;
                var entry_contents = catalog_entry_html(catalog[i]);
                l += `<li><a class="dropdown-item" href="#">${entry_contents}</a></li>`;
            }
            $(sel_catalog_list).html(l);
            var contents = "";
            if (filename_selected)
                contents = $(sel_catalog_list+ " li a span[data-filename='"+filename_selected+"']").parent().html();
            else
                contents = $(sel_catalog_list+ " li a").first().html();

            $(sel_catalog_button).html(contents);

            // use #catalog-list dropdown menu as select
            $(sel_catalog_list+ " li a").click(function() {
                    var selected_contents = $(this).html();
                    $(sel_catalog_button).html(selected_contents);
                    catalog_changed(catalog_name);
                });
            catalog_changed(catalog_name);
         },
      });
   }

function signer_selected() {
    var signername = $(this).data("signer");
    var current_contents = $("#signer-button").html();
    var selected_contents = $(this).html();
    $("#signer-button").html('<span class="spinner-border spinner-border-sm"></span>');
    $.post({
         url: "setsigner" + '/' + get_current_filename() + '/' + signername,
         success: function(result) {
                    if (result.success)
                    {
                        $("#signer-button").html(selected_contents);
                        start_main_tree();
                    }
                    else
                    {
                        $("#signer-button").html(current_contents);
                        toast_error(result.message);
                    }
                }
     });
}

function show_siteinfo() {
      $.get({
         url: "siteinfo",
         success: function(data) {
            $("#mainmodal-body").html(data);
            licenses_toc();
            $("#mainmodal-title").html("<h1>Packman</h1>");
            $("#mainmodal").modal('show');
         },
      });
}
function search() {
    var text = $("#searchinput").val();
    $.get({
         url: "search/"+get_current_filename()+"/"+text,
         success: function(data) {
                    $("#mainmodal-title").html("");
                    $("#mainmodal-container").addClass("d-table");
                    $("#mainmodal").on("hide.bs.modal", function() {
                         $("#mainmodal-container").removeClass("d-table");
                        });
                    $("#mainmodal-body").html(data);
                    $("#mainmodal").modal("show");
                    $(".nodelink").click(function() {
                            jump_to_nodelink($(this));
                            $("#mainmodal").modal('hide');
                        });
              }
     });
}

function issues_circles(nberrors, nbwarnings) {
    var content='';
    if (nberrors)
        content += `<span class="valbadge badge rounded-pill bg-danger">${nberrors}</span>`;
    if (nbwarnings)
        content += `<span class="valbadge badge rounded-pill bg-warning">${nbwarnings}</span>`;
    return content;
}

function update_validation_button() {
    $("#validate-fail,#validate-ok,#validate-unknown,#validate-nberrors,#validate-nbwarnings").addClass('d-none');
    if (!current_is_project())
    {
        var node = $.ui.fancytree.getTree("#tree").getFirstChild();
        $("#validate-nberrors").text(node.data.nberrors);
        $("#validate-nbwarnings").text(node.data.nbwarnings);
        if (node.data.nberrors)
            $("#validate-nberrors").removeClass("d-none");
        if (node.data.nbwarnings)
            $("#validate-nbwarnings").removeClass("d-none");
        if (node.data.nberrors+node.data.nbwarnings)
            $("#validate-fail").removeClass('d-none');
        else
            $("#validate-ok").removeClass('d-none');
    }
    else
    {
        $("#validate-unknown").removeClass('d-none');
        $("#validate-numbers").empty();
        $("#validate").addClass('btn-secondary');
    }
}

function fill_validation_report(node, issues) {
    var tree = $.ui.fancytree.getTree("#tree");
    $("#mainmodal-body").empty();
    var nberrors = 0;
    var nbwarnings = 0;
    var content = '';
    for (var i = 0; i < issues.length; i++)
    {
        var issue = issues[i];
        if (issue.severity == 'error')
            nberrors++;
        if (issue.severity == 'warning')
            nbwarnings++;
        if (issue.hasOwnProperty('path'))
            node_path = issue.path
        else
            node_path = get_title_path(tree.getNodeByKey(issue.key));
        content += '<tr>';
        content += `<td>${i+1}</td>`;
        content += '<td class="text-center">';
        if (issue.severity=='error')
            content += `<span class="badge rounded-pill bg-danger">${issue.severity}</span>`
        else
            content += `<span class="badge rounded-pill bg-warning">${issue.severity}</span>`
        content += '</td>';
        content += `<td>${issue.category}</td>`;
        content += `<td><span class="nodelink" data-nodekey="${issue.key}" data-nodekeypath="${issue.keypath}">${node_path}</span></td>`;
        content += `<td>${issue.text}</td>`;
        content += '</tr>';
    }
    $("#valreport-nberrors").text(nberrors);
    $("#valreport-nbwarnings").text(nbwarnings);
    if (nberrors+nbwarnings == 0)
        $("#valreport-table").hide();
    else
        $("#valreport-table").show();
    $("#valreport-rows").html(content);
    $("#valreport-object").text(node.title);
    $("#valreport-platform").text(get_current_platform());
    return {"nberrors":nberrors, "nbwarnings":nbwarnings};
}

function show_all_issues() {
    var node = $.ui.fancytree.getTree("#tree").getFirstChild();
    $.get({
         url: "allissues/"+get_current_filename(),
         success: function(issues) {
                fill_validation_report(node, issues);
                show_validation_issues();
            }
         });
}

function show_validation_issues() {
    $("#mainmodal-title").html("");
    $("#mainmodal-body").html($("#validation_report").html());
    $("#mainmodal-container").addClass("d-table");
    $("#mainmodal").on("hide.bs.modal", function() {
            $("#mainmodal-container").removeClass("d-table");
        } );
    $("#mainmodal").modal("show");
    $(".nodelink").click(function() { jump_to_nodelink($(this));$("#mainmodal").modal('hide'); });

}

function jump_to_nodelink(obj) {
    var tree = $.ui.fancytree.getTree("#tree");
    var key = obj.data("nodekey");
    var node = tree.getNodeByKey(key);
    if (node)
       node.setActive();
    else
    {
        var keypath = obj.data("nodekeypath");
        tree.loadKeyPath(keypath).done( function() {
            tree.getNodeByKey(key).setActive();
        });
    }
}

$(document).ready(function() {
    // enable boostrap tooltips
    $('[data-bs-toggle="tooltip"]').tooltip({trigger : 'hover', delay:500});
    // fade dialog only on show
    $("#mainmodal").on('hide.bs.modal', function (event) { $("#mainmodal").removeClass('fade'); });
    $("#mainmodal").on('show.bs.modal', function (event) { $("#mainmodal").addClass('fade'); });
    // signer select
    $("#signer-list li a").click(signer_selected);
    // export select
    $("#export").on('show.bs.dropdown', function (event)
            {
                var signer_display = $("#signer-button").text().trim();
                var selnormal = $("#export a[data-exporttype='normal']");
                selnormal.html('Export <small class="text-muted">('+signer_display+")</small>");
            });

    $("#catalogremove").click(remove_current);
    $("#export a").click(do_export);
    $("#createproject").click(create_project_name);
    $("#catalogadd").click(add_to_catalog);
    $("#opensiteinfo").click(show_siteinfo);
    $("#validate").click(show_all_issues);
    $("#delete").click(delete_selected);
    $("#undo").click(undo);
    $("#redo").click(redo);
    $("#search").click(search);
    $("#searchinput").on('keyup', function(e) { if (e.key === 'Enter') search(); });
    $("#add-from-catalog").click(show_catalog2);
    $("#add-from-disk").click(add_from_disk_form);
    $("#signer-users").click(signer_users);
    update_catalog("catalog");
});

//######## Actions
function unique(array) {
    let unique_array = [...new Set(array)];
    return unique_array;
}
function get_key_from_keypath(keypath) {
    var keys = keypath.split("/");
    return keys.at(-1);
}
function get_parent_key_from_keypath(keypath) {
    var keys = keypath.split("/");
    return keys.at(-2);
}
function get_parent_keys_from_keypaths(keypaths) {
    var parent_keys = [];
    for (var i = 0; i < keypaths.length; i++)
        parent_keys.push(get_parent_key_from_keypath(keypaths[i]));
    return parent_keys;
}

function do_effects(effects) {
    var tree = $.ui.fancytree.getTree("#tree");
    for (var i = 0; i < effects.length ; i++)
    {
        var effect = effects[i];
        if (effect.name=='delete')
        {
            var node = tree.getNodeByKey(effect.key);
            // ignore if node is not yet loaded
            if (node)
                node.remove();
        }
        else if (effect.name=='add')
        {
            var parent_key = effect.parent_key;
            var parent_node = tree.getNodeByKey(parent_key);
            // ignore if node is not yet loaded
            if (parent_node)
            {
                var index = effect.index;
                if (index == parent_node.countChildren(false))
                    parent_node.addChildren(effect.node);
                else
                    parent_node.addChildren(effect.node, effect.index);
            }
        }
        else if (effect.name=='chmod')
        {
            var node = tree.getNodeByKey(effect.key);
            $tdList = $(node.tr).find(">td");
            $tdList.eq(3).text(effect.mode);
        }
    }
}
function do_action(route, args) {
    if (args.hasOwnProperty('nodes'))
    {
        args.node_paths = get_title_paths(args.nodes);
        delete args.nodes;
    }
    if (args.hasOwnProperty('dst_node'))
    {
        args.dst_node_path = get_title_path(args.dst_node);
        delete args.dst_node;
    }
    if (args.hasOwnProperty('node'))
    {
        args.node_path = get_title_path(args.node);
        delete args.node;
    }
    $.post({
         url: route + '/' + get_current_filename(),
         data: JSON.stringify(args),
         dataType: "json",
         contentType: "application/json; charset=utf-8",
         success: function(result) {
                    if (result.success)
                    {
                        do_effects(result.effects);
                        update_operations_info(result);
                        update_viewcontent();
                    }
                    else
                        toast_error(result.message);
                }
     });
}

function delete_selected() {
    var tree = $.ui.fancytree.getTree("#tree");
    var nodes = tree.getSelectedNodes();
    if (nodes.length)
        do_action('deletenodes', {'nodes': nodes });
}

function delete_active() {
    var tree = $.ui.fancytree.getTree("#tree");
    var nodes = [ tree.getActiveNode() ];
    if (nodes.length)
        do_action('deletenodes', {'nodes': nodes });
}

function rename(node, newname) {
    do_action('rename', {'node': node , 'newname': newname});
}

function chmod(node, strnewmode) {
    do_action('chmod', {'node': node , 'strnewmode': strnewmode});
}

function newdir(node, newdirname) {
    do_action('newdir', {'node': node , 'newdirname': newdirname});
}

function move(node, dst_node) {
    do_action('move', {'node': node , 'dst_node': dst_node});
}

function copy(src_filename, node, dst_node) {
    do_action('copy', {'src_filename': src_filename, node , 'dst_node': dst_node});
}

function undo() {
    do_action('undo', {});
}

function redo() {
    do_action('redo', {});
}

//######## UPLOADS
var Upload = function (file) {
    this.file = file;
};

Upload.prototype.doUpload = function() {
    var that = this;
    var formdata = new FormData();

    // add assoc key values, this will be posts values
    var filename = this.file.name;
    formdata.append("file", this.file, filename);
    formdata.append("upload_file", true);
    var platform = $('#platform').find(":selected").text();
    var filetype = $('#filetype').find(":selected").text();
    $('#progress').removeClass('d-none');
    $('#upload').prop("disabled", true);
    $('#upload-spinner').removeClass('d-none');
    $('#upload-text').text("Uploading...");

    $.post({
        url: "/upload/"+platform+"/"+filetype,
        xhr: function() {
            var myXhr = $.ajaxSettings.xhr();
            if (myXhr.upload) {
                myXhr.upload.addEventListener('progress', that.progressHandling, false);
            }
            return myXhr;
        },
        success: function(data) {
                    update_catalog("catalog",that.secure_filename);
                },
        async: true,
        data: formdata,
        cache: false,
        contentType: false,
        processData: false,
        timeout: 120000
    });
};

Upload.prototype.progressHandling = function(event) {
    var percent = 0;
    var position = event.loaded || event.position;
    var total = event.total;
    if (event.lengthComputable) {
        percent = Math.ceil(position / total * 100);
    }
    // update progressbars classes so it fits your code
    $("#progress-bar").css("width", percent + "%");
    $("#progress-bar").text(percent + "%");
    if (percent == 100)
        $('#upload-text').text("Processing...");
};


//##### Licences
function licenses_toc() {
    var toc = $("#licenses_toc");
    $('a.license').each(function() {
        $(this).attr('name', $(this).text());
        $(this).after('&nbsp;&nbsp;&nbsp;<a href="#licenses_toc">&uarr;</a>');
        var item = $('<li><a href="#'+$(this).text()+'">'+$(this).text()+'</a></li>');
        toc.append(item);
    });
};
