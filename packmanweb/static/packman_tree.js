// Main tree used for display and edit
function stop_main_tree() {
    $("#viewcontent").empty();
    $("#breadcrumbs").empty();
    var tree = $.ui.fancytree.getTree("#tree");
    if (tree != null)
    {
        $("#tree").off();
        tree.clear();
        tree.destroy();
    }
}
function start_main_tree() {
    stop_main_tree();
    $("#tree").removeClass("d-none");
    if (get_current_filename() == null)
    {
        $("#tree").addClass("d-none");
        return;
    }
    var active_extensions = ["table", "gridnav"];
    if (current_is_project())
        active_extensions.push("dnd5", "edit");

    $("#tree").fancytree({
        titlesTabbable: true,
        quicksearch: true,
        checkbox: function(event, data) {
                    var parentnode = data.node.getParent();
                    if (current_is_project() && !parentnode.isRootNode())
                    {
                        if (parentnode.data.writable)
                            return true;
                    }
                    return false;
                },
        scrollParent: $("#treeScrollParent"),
        scrollOfs: {top: 10, bottom: 10},
        treeId: "tree",
        source: function() { return { url: "tree_data/" + get_current_filename() }; },
        lazyLoad: function(event, data) {
            var url = "tree_data/" + get_current_filename();
            if (data.node.getLevel() > 1)
            {
                var path = get_title_path(data.node)
                if (path=='.')
                    path='%2E';
                else
                    path = encodeURIComponent(path);
                url += '/' + path;
            }
            data.result = { url: url };
        },
        extensions: active_extensions,

        init: function(e, data) {
            var node = data.tree.getFirstChild();
            node.setExpanded();
            update_validation_button();
            var signer_text = get_signer_text(node.data.signername);
            $("#signer-button").text(signer_text);
            $("#signer-button").data("signer", node.data.signername);
        },

        activate: function(e, data) {
            var tree = $.ui.fancytree.getTree("#tree");
            var node = tree.getActiveNode();
            if (node) {
                var path=get_color_title(node, true);
                node=node.getParent();
                while (node.getLevel() > 0) {
                    var sep = "/";
                    path = get_color_title(node, true) + sep + path;
                    node = node.getParent();
                }
                $("#breadcrumbs").html(path);
                update_viewcontent();
                $(".nodelink").click(function() { jump_to_nodelink($(this)); });
            }
        },
        dnd5: {
            preventVoidMoves: true,
            preventRecursion: true,
            autoExpandMS: 200,
            dragStart: function(node, data) {
                return node.parent.data.writable;
            },
            dragEnter: function(node, data) {
                return dragEnter(node, data);
            },
            dragOver: function(node, data) {
                return true;
            },
            dragDrop: function(node, data) {
                var maintree =  $.ui.fancytree.getTree("#tree");
                var secondtree =  $.ui.fancytree.getTree("#tree2");
                if (data.otherNode.tree == maintree)
                {
                    move(data.otherNode, node);
                }
                else if (data.otherNode.tree == secondtree)
                {
                    var filename = get_current_filename("catalog2");
                    copy(filename, data.otherNode, node)
                }
            },
        },
        edit: {
            triggerStart: ["f2", "shift+click", "mac+enter"],
            beforeEdit: function(event, data) {
                return (!data.node.parent.isRootNode() && data.node.data.writable);
            },
            beforeClose: function(event, data) {
                rename(data.node, data.input.val());
                data.save = false;
            },
        },
        table: {
            indentation: 20,
            nodeColumnIdx: 0,
        },
        gridnav: {
            autofocusInput: false,
            handleCursorKeys: true,
        },
        renderColumns: function(event, data) {
            var node = data.node,
            $tdList = $(node.tr).find(">td");

            var icons_content = "";
            if (!current_is_project())
            {
                var nberrors = 0;
                var nbwarnings = 0;
                var errortip = "";
                var warningtip = "";
                for (var i = 0; i < node.data.issues.length; i++)
                {
                    if (node.data.issues[i].severity == 'error')
                        nberrors += 1;
                    else if (node.data.issues[i].severity == 'warning')
                        nbwarnings += 1;
                    errortip += node.data.issues[i].category + ' - '  + node.data.issues[i].text + "<br/>";
                }
                icons_content += issues_circles(nberrors, nbwarnings, errortip, warningtip);
            }
            else
            {
                if (!node.data.writable)
                    icons_content += `<i class="fs-6 bi bi-lock-fill"></i>`;
            }

            $tdList.eq(1).html(icons_content);
            $tdList.eq(2).text(node.data.user);
            $tdList.eq(3).text(node.data.mode);
            //$tdList.eq(3).text(node.key);
            $tdList.eq(4).text(node.data.size);
            $tdList.eq(5).text(node.data.auser);
            $tdList.eq(6).text(node.data.agroup);

            $span = $(node.span)
            const text_icon = ['Dlfile', 'Bundle', 'Package', 'UPfile', 'Signature', 'Manifest'];
            if (text_icon.includes(node.data.type))
            {
                var icon_span = $span.find("> span.fancytree-icon");
                icon_span.addClass(["cartouche-fixed", node.data.type]);
                icon_span.removeClass("fancytree-icon");
                icon_span.attr("data-ctext", node.data.type);
                icon_span.css("background-color", "var(--"+node.data.type+"-color");
            }
        },
        modifyChild: function(event, data) {
            data.tree.info(event.type, data);
        },
    })
    .on('click', '.valbadge', function(e) {
        var node = $.ui.fancytree.getNode(e);
        fill_validation_report(node, node.data.issues);
        show_validation_issues();
        e.stopPropagation();
    })
    .on("myCommand", function(event, data) {
        // Custom event handler
        var refNode,
        moveMode,
        tree = $.ui.fancytree.getTree("#tree");
        node = tree.getActiveNode();

        switch (data.cmd) {
            case "delete_selected":
                if (current_is_project() && node && node.isSelected())
                    delete_selected();
                break;
            case "delete":
                if (current_is_project() && node && node.parent && node.parent.data.writable)
                    delete_active();
                break;
            case "rename":
                if (current_is_project() && node && node.data.writable)
                    tree.applyCommand(data.cmd, node);
                break;
            case "chmod":
                if (current_is_project() && node && node.data.writable)
                    ugpermsform();
                break;
            case "newdir":
                if (current_is_project() && node && node.data.writable)
                    newdir(node, "new_folder");
                break;
            case "cut":
                CLIPBOARD = { mode: data.cmd, data: node };
                break;
            case "copy":
                CLIPBOARD = {
                    mode: data.cmd,
                    data: node.toDict(true, function(dict, node) {
                        delete dict.key;
                    }),
                };
                break;
            case "clear":
                CLIPBOARD = null;
                break;
            case "paste":
                if (CLIPBOARD.mode === "cut") {
                    // refNode = node.getPrevSibling();
                    CLIPBOARD.data.moveTo(node, "child");
                    CLIPBOARD.data.setActive();
                } else if (CLIPBOARD.mode === "copy") {
                    node.addChildren(CLIPBOARD.data).setActive();
                }
                break;
            default:
                alert("Unhandled command: " + data.cmd);
                return;
        }
        return false;
    })
    .on("keydown", function(e) {
        var cmd = null;

        switch ($.ui.fancytree.eventToString(e)) {
            case "del":
            case "meta+backspace": // mac
                cmd = "delete";
                break;
            // "f2" is already triggered by ext-edit plugin with cmd = "rename"
        }
        if (cmd) {
            $(this).trigger("myCommand", { cmd: cmd });
            return false;
        }
    });

    if (current_is_project())
    {
        var tree = $.ui.fancytree.getTree("#tree");
        $("#tree").contextMenu({
            selector: 'span.fancytree-node',
            events: {
                show : function(options){
                        var node = tree.getActiveNode();
                        return !node.parent.isRootNode();
                    },
            },
            callback: function(key, options) {
                $("#tree").trigger("myCommand", { cmd: key });
            },
            items: {
                "rename": {
                    name: "Rename",
                    disabled: function(key, opt) {
                        var node = tree.getActiveNode();
                        return !node.data.writable;
                    }
                },
                "chmod": {
                    name: "Permissions",
                    disabled: function(key, opt) {
                        var node = tree.getActiveNode();
                        return !node.data.writable;
                    }
                },
                "newdir": {
                    name: "New folder",
                    disabled: function(key, opt) {
                        var node = tree.getActiveNode();
                        if (node && node.data.writable && (node.data.type != "File"))
                            return false;
                        return true;
                    }
                },
                "delete": {
                    name: "Delete",
                    disabled: function(key, opt) {
                        var node = tree.getActiveNode();
                        if (node && node.parent && node.parent.data.writable)
                            return false;
                        return true;
                    }
                },
                "delete_selected": {
                    name: "Delete selected",
                    disabled: function(key, opt) {
                        var node = tree.getActiveNode();
                        if (node.isSelected())
                            return false;
                        return true;
                    }
                },
            }
        });
    }
}

// Secondary tree used for adding from catalog

function stop_second_tree() {
    var tree = $.ui.fancytree.getTree("#tree2");
    if (tree != null)
    {
        $("#tree2").off();
        tree.clear();
        tree.destroy();
    }
}
function start_second_tree() {
    stop_second_tree();
    $("#tree2").removeClass("d-none");
    if (get_current_filename("catalog2") == null)
    {
        $("#tree2").addClass("d-none");
        return;
    }
    var active_extensions = ["table", "gridnav", "dnd5"];

    $("#tree2").fancytree({
        titlesTabbable: true,
        quicksearch: true,
        scrollParent: $("#treeScrollParent2"),
        scrollOfs: {top: 10, bottom: 10},
        treeId: "tree2",
        source: function() { return { url: "tree_data/" + get_current_filename("catalog2") }; },
        lazyLoad: function(event, data) {
            var url = "tree_data/" + get_current_filename("catalog2");
            if (data.node.getLevel() > 1)
            {
                var path = get_title_path(data.node)
                if (path=='.')
                    path='%2E';
                else
                    path = encodeURIComponent(path);
                url += '/' + path;
            }
            data.result = { url: url };
        },
        extensions: active_extensions,

        init: function(e, data) {
            var node = data.tree.getFirstChild();
            node.setExpanded();
        },
        dnd5: {
            preventVoidMoves: true,
            preventRecursion: true,
            autoExpandMS: 200,
            dragStart: true,
        },
        table: {
            indentation: 20,
            nodeColumnIdx: 0,
        },
        gridnav: {
            autofocusInput: false,
            handleCursorKeys: true,
        },
        renderColumns: function(event, data) {
            var node = data.node,
            $tdList = $(node.tr).find(">td");
            $tdList.eq(1).empty();
            $tdList.eq(2).text(node.data.user);
            $tdList.eq(3).text(node.data.mode);
            $tdList.eq(4).text(node.data.size);
            $tdList.eq(5).text(node.data.auser);
            $tdList.eq(6).text(node.data.agroup);

            $span = $(node.span)
            const text_icon = ['Dlfile', 'Bundle', 'Package', 'UPfile', 'Signature', 'Manifest'];
            if (text_icon.includes(node.data.type))
            {
                var icon_span = $span.find("> span.fancytree-icon");
                icon_span.addClass(["cartouche-fixed", node.data.type]);
                icon_span.removeClass("fancytree-icon");
                icon_span.attr("data-ctext", node.data.type);
                icon_span.css("background-color", "var(--"+node.data.type+"-color");
            }
        },
        modifyChild: function(event, data) {
            data.tree.info(event.type, data);
        },
    })
    .on("myCommand", function(event, data) {
        // Custom event handler
        var refNode,
        moveMode,
        tree = $.ui.fancytree.getTree("#tree2");
        node = tree.getActiveNode();

        switch (data.cmd) {
            case "delete_selected":
                if (current_is_project() && node && node.isSelected())
                    delete_selected();
                break;
            case "delete":
                if (current_is_project() && node && node.parent && node.parent.data.writable)
                    delete_active();
                break;
            case "rename":
                if (current_is_project() && node && node.data.writable)
                    tree.applyCommand(data.cmd, node);
                break;
            case "cut":
                CLIPBOARD = { mode: data.cmd, data: node };
                break;
            case "copy":
                CLIPBOARD = {
                    mode: data.cmd,
                    data: node.toDict(true, function(dict, node) {
                        delete dict.key;
                    }),
                };
                break;
            case "clear":
                CLIPBOARD = null;
                break;
            case "paste":
                if (CLIPBOARD.mode === "cut") {
                    // refNode = node.getPrevSibling();
                    CLIPBOARD.data.moveTo(node, "child");
                    CLIPBOARD.data.setActive();
                } else if (CLIPBOARD.mode === "copy") {
                    node.addChildren(CLIPBOARD.data).setActive();
                }
                break;
            default:
                alert("Unhandled command: " + data.cmd);
                return;
        }
        return false;
    })
}
