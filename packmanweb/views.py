import base64
import io
import json
import shutil
from pathlib import Path
from flask import Flask, jsonify, request, flash, redirect, send_file
from flask.helpers import send_from_directory, make_response
from flask.templating import render_template
from werkzeug.utils import secure_filename

from packmancli.post_signingportal import PostSigningPortalCommand
from packmancli.pre_signingportal import PreSigningPortalCommand
from packmanlib.about import __version__
from packmanlib.asn1.certificate import Certificate
from packmanlib.asn1.cmsencryption import CmsEncryption
from packmanlib.asn1.cmssignature import CmsSignature
from packmanlib.asn1.p7signature import P7Signature
from packmanlib.node import Dlfile, Bundle, Package, UPfile
from packmanlib.io import ArchiveReader, ArchiveWriter
from packmanlib.platform import Platform
from packmanlib.signers.basesigner import SignatureError
from packmanlib.signers.signerfactory import SIGNER_TYPE_NO
from packmanlib.treeinternal import TreeInternal
from packmanlib.utils import file_mode_string_to_file_mode
from packmanlib.validation import Report
from packmanlib.vosconstants import USER_USR_PREFIX, USER_SYS_PREFIX
from packmanweb.fancytreeoperations import FancyTreeOperation
from packmanweb.contenttype import ContentType
from packmanweb.fancytree import get_fancytree, node_to_key, node_to_keypath
from packmanweb.search import search_text

THIRD_PARTY_LICENSE_PATH = Path('LICENSE.md')
UPLOAD_FOLDER = Path.home() / '.packman' / 'uploads'
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {'tar', 'tgz'}

app = Flask("packmanweb", static_url_path='', static_folder='static', template_folder='templates')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.secret_key = ''


def pickle_info_path(filename):
    return UPLOAD_FOLDER / f"{filename}_storage" / "info.json"


def pickle_storage_path(filename):
    return UPLOAD_FOLDER / f"{filename}_storage"


def pickle_archive_path(filename):
    return UPLOAD_FOLDER / f"{filename}.pa"


def pickle_project_path(filename):
    return UPLOAD_FOLDER / f"{filename}.pp"


def get_pickle_path(filename):
    for ext in ['.pa', '.pp']:
        path = UPLOAD_FOLDER / f"{filename}{ext}"
        if path.exists():
            return path
    return None


@app.route("/")
def index():
    return render_template('index.html', version=__version__)


@app.route("/siteinfo")
def siteinfo():
    licenses_lines = []
    if THIRD_PARTY_LICENSE_PATH.exists():
        with THIRD_PARTY_LICENSE_PATH.open("r") as fp:
            lines = fp.readlines()
            marker_found = False
            for line in lines:
                if marker_found:
                    licenses_lines.append(line)
                else:
                    if line.startswith('# Third-party licenses'):
                        marker_found = True
    return render_template('siteinfo.html', version=__version__, licenses="".join(licenses_lines))


@app.route("/tree_data/<filename>")
@app.route("/tree_data/<filename>/<path:nodepath>")
def tree_data(filename, nodepath=None):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    node = archive
    if nodepath:
        node = archive.find(nodepath)
    content = get_fancytree(node)
    if not nodepath:
        content[0]['data']['nberrors'] = archive.nberrors
        content[0]['data']['nbwarnings'] = archive.nbwarnings
    return jsonify(content)


@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory(Path(__file__).parent / 'static', path)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/viewcontent/<filename>')
@app.route('/viewcontent/<filename>/<path:nodepath>')
def viewcontent(filename, nodepath='/'):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    node = archive.find(nodepath)
    if node:
        if node.tarinfo and node.tarinfo.issym():
            return render_template('raw.html', raw="-> " + node.tarinfo.linkname, title='Symlink')
        title = f"Content of '{node.name}'"
        content_type = ContentType.get_contenttype(node)
        if content_type == "crt":
            cert = Certificate()
            cert.parse(node.file_content.get_value())
            return render_template('dicttree.html', dictree=cert.get_result(), title=title)
        elif content_type == "p7s":
            sig = P7Signature()
            sig.parse(node.file_content.get_value())
            return render_template('dicttree.html', dictree=sig.get_result(), title=title)
        elif content_type == "cmss":
            cms = CmsSignature()
            cms.parse(node.file_content.get_value())
            return render_template('dicttree.html', dictree=cms.get_result(), title=title)
        elif content_type == "cmse":
            cms = CmsEncryption()
            cms.parse(node.file_content.get_value())
            return render_template('dicttree.html', dictree=cms.get_result(), title=title)
        elif content_type == "raw":
            return render_template('raw.html', raw=node.file_content.get_value_str(), title=title, filename=filename, nodepath=nodepath)
        elif content_type in ["png", "jpg", "gif"]:
            content_str = base64.standard_b64encode(node.file_content.get_value()).decode()
            return render_template('image.html', image_type=content_type, base64_content=content_str, title=title)
    return ''


@app.route('/setcontent/<filename>/<path:nodepath>', methods=['POST'])
def setcontent(filename, nodepath):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    node = archive.find(nodepath)
    if node and node.file_content:
        data = request.get_data()
        node.file_content.set_value(data)
        ArchiveWriter.write_pickled_file(archive, pickle_archive_path(filename))
    return ''

@app.route('/secondarytree/<filename>')
def secondarytree(filename):
    return render_template('secondarytree.html')


@app.route('/allissues/<filename>')
def allissues(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    report = archive.report.update()
    issues = []
    for issue in report.get_all_issues():
        issues.append({'path': issue.node.get_path(),
                       'key': node_to_key(issue.node),
                       'keypath': node_to_keypath(issue.node),
                       'severity': issue.severity,
                       'category': issue.category,
                       'text': issue.text}
                      )
    return jsonify(issues)


@app.route('/catalog')
def catalog():
    result = []
    for glob, edit in [('*.pa', False), ('*.pp', True)]:
        for file in UPLOAD_FOLDER.glob(glob):
            info_path = pickle_info_path(file.stem)
            if info_path.exists():
                with info_path.open("r") as fp:
                    result.append(json.load(fp))
    return jsonify(result)


@app.route('/remove/<filename>', methods=['DELETE'])
def remove(filename):
    get_pickle_path(filename).unlink()
    storage_path = pickle_storage_path(filename)
    if storage_path.exists():
        shutil.rmtree(storage_path)
    return ''


@app.route("/uploadform")
def uploadform():
    return render_template('uploadform.html', platform_list=Platform.UI_SUPPORTED)

@app.route("/addfromdiskform")
def addfromdiskform():
    return render_template('addfromdiskform.html')

@app.route("/ugpermsform")
def ugpermsform():
    return render_template('ugpermsform.html')

@app.route("/projectnameform/<filename>")
def projectnameform(filename):
    return render_template('newproject.html', name=filename)


@app.route('/upload/<platform>/<filetype>', methods=['POST'])
def upload(platform, filetype):
    # check if the post request has the file part
    if 'file' not in request.files:
        flash('No file part')
        return redirect(request.url)
    f = request.files['file']
    if f.filename == '' or not allowed_file(f.filename):
        flash('Wrong file selected')
        return redirect(request.url)
    else:
        if filetype == 'Dlfile':
            archive = Dlfile(platform)
        elif filetype == 'Bundle':
            archive = Bundle(platform)
        elif filetype == 'Package':
            archive = Package(platform)
        elif filetype == 'UPfile':
            archive = UPfile(platform)
        else:
            raise ValueError(f"invalid filetype '{filetype}'")
        filename = secure_filename(f.filename)
        fileobj = io.BufferedRandom(io.BytesIO())
        fileobj.write(f.read())
        fileobj.seek(0)
        ArchiveReader.read_fileobj(archive, fileobj, filename)
        storage_path = pickle_storage_path(filename)
        if storage_path.exists():
            shutil.rmtree(storage_path)
        storage_path.mkdir()
        info_path = pickle_info_path(filename)
        with info_path.open("w") as fp:
            json.dump({"name": filename, "edit": False, "type": archive.get_type_str(),
                       "platform": archive.get_platform().name}, fp)
        TreeInternal.setup_filecontent_storage(archive, storage_path)
        archive.set_signer(SIGNER_TYPE_NO)
        report = archive.report.update()
        report.add_to_nodes()
        ArchiveWriter.write_pickled_file(archive, pickle_archive_path(filename))
    return ''


@app.route('/export/<filename>/<exporttype>')
def export(filename, exporttype):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    # move storage to in-memory to avoid keeping any modification (fixes, signature, etc.) in the tree storage
    TreeInternal.setup_filecontent_storage(archive, None, destroy=False)
    fileobj = io.BufferedRandom(io.BytesIO())
    try:
        if exporttype == "presigning":
            PreSigningPortalCommand.do_command(archive, fileobj)
        elif exporttype == "postsigning":
            PostSigningPortalCommand.do_command(archive, fileobj)
        else:
            ArchiveWriter.write_fileobj(archive, fileobj)
        fileobj.seek(0)
        return send_file(fileobj, mimetype='application/octet-stream')
    except SignatureError as e:
        return make_response(jsonify({'success': False, 'message': str(e)}), 404)


@app.route('/checkname/<newname>')
def checkname(newname):
    secure_newname = secure_filename(newname)
    dstpath = get_pickle_path(secure_newname)
    if dstpath:
        return jsonify({'success': False, 'message': f"'{newname}' already exists"})
    return jsonify({'success': True, 'secure_filename': secure_newname})


@app.route('/createproject/<filename>/<newname>', methods=['POST'])
def createproject(filename, newname):
    dstpath = get_pickle_path(newname)
    if dstpath:
        return jsonify({'success': False, 'message': f"'{newname}' already exists"})
    dstpath = pickle_project_path(newname)
    archive = ArchiveReader.read_pickled_file(pickle_archive_path(filename))
    archive.name = newname
    archive.start_trace_actions()
    FancyTreeOperation(archive)
    storage_path = pickle_storage_path(newname)
    if storage_path.exists():
        shutil.rmtree(storage_path)
    storage_path.mkdir()
    info_path = pickle_info_path(newname)
    with info_path.open("w") as fp:
        json.dump({"name": newname, "edit": True, "type": archive.get_type_str(),
                   "platform": archive.get_platform().name}, fp)
    TreeInternal.setup_filecontent_storage(archive, storage_path, destroy=False)
    ArchiveWriter.write_pickled_file(archive, dstpath)
    return jsonify({'success': True})


@app.route('/get_operation_info/<filename>')
def get_operation_info(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    result = FancyTreeOperation.get_operations_info(archive)
    return jsonify(result)


@app.route("/search/<filename>/<text>")
def search(filename, text):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    nodes = search_text(archive, text)
    return render_template('search_result.html', name=filename, text=text, nodes=nodes)


@app.route('/deletenodes/<filename>', methods=['POST'])
def deletenodes(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    result = archive.ft_operations.delete(req['node_paths'])
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)

@app.route('/add/<filename>/<path:parent_nodepath>', methods=['POST'])
def add(filename, parent_nodepath):
    # check if the post request has the file part
    if 'file' not in request.files:
        flash('No file part')
        return redirect(request.url)
    f = request.files['file']
    if f.filename == '':
        flash('Wrong file selected')
        return redirect(request.url)
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    filecontent = f.read()
    result = archive.ft_operations.add(f.filename, parent_nodepath, filecontent)
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)

@app.route('/rename/<filename>', methods=['POST'])
def rename(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    result = archive.ft_operations.rename(req['node_path'], req['newname'])
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)


@app.route('/move/<filename>', methods=['POST'])
def move(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    result = archive.ft_operations.move(req['node_path'], req['dst_node_path'])
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)


@app.route('/copy/<filename>', methods=['POST'])
def copy(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    src_path = get_pickle_path(req['src_filename'])
    src_archive = ArchiveReader.read_pickled_file(src_path)
    result = archive.ft_operations.copy(src_archive, req['node_path'], req['dst_node_path'])
    # update the storage as new nodes have arrived
    storage_path = pickle_storage_path(filename)
    TreeInternal.setup_filecontent_storage(archive, storage_path, destroy=False)
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)

@app.route('/chmod/<filename>', methods=['POST'])
def chmod(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    newmode = file_mode_string_to_file_mode(req['strnewmode'])
    result = archive.ft_operations.chmod(req['node_path'], newmode)
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)

@app.route('/newdir/<filename>', methods=['POST'])
def newdir(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    req = request.get_json()
    result = archive.ft_operations.newdir(req['node_path'], req['newdirname'])
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)

@app.route('/undo/<filename>', methods=['POST'])
def undo(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    result = archive.ft_operations.undo()
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)


@app.route('/redo/<filename>', methods=['POST'])
def redo(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    result = archive.ft_operations.redo()
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify(result)


@app.route('/setsigner/<filename>/<signername>', methods=['POST'])
def setsigner(filename, signername):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    try:
        archive.set_signer(signername)
    except SignatureError as e:
        return jsonify({'success': False, 'message': str(e)})
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify({'success': True})


@app.route("/signerusersform/<filename>")
def signerusersform(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    signer = archive.signer
    prefixmap = signer.get_users_prefixmap()
    allusr = all([user['allowed'] for user in prefixmap[USER_USR_PREFIX]])
    allsys = all([user['allowed'] for user in prefixmap[USER_SYS_PREFIX]])
    allother = all([user['allowed'] for user in prefixmap['other']])
    return render_template('signerusers.html', usrlist=prefixmap[USER_USR_PREFIX], allusr=allusr,
                           syslist=prefixmap[USER_SYS_PREFIX], allsys=allsys,
                           otherlist=prefixmap['other'], allother=allother,
                           signer_name=signer.get_name())


@app.route("/setsignerusers/<filename>", methods=['POST'])
def setsignerusers(filename):
    path = get_pickle_path(filename)
    archive = ArchiveReader.read_pickled_file(path)
    signer = archive.signer
    allowed_users = request.get_json()
    signer.set_allowed_users(allowed_users)
    ArchiveWriter.write_pickled_file(archive, path)
    return jsonify({'success': True})
