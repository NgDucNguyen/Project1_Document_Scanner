"""Pilot fine-tune LSTM: 5 dòng thường/1 dòng dấu dễ nhầm; không sửa chữ hậu kỳ."""
import argparse
import csv
from collections import Counter
from functools import lru_cache
import tempfile

import cv2
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import hashlib
import html
import itertools
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import time
import unicodedata

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    from . import vietnamese as vie
    from .vietnamese import check_base_model as check_model, BASE_MODEL_DIR as MODEL_DIR
    from .recognize import TESSERACT_PATH, recognize_image
    from .metrics import edit_distance, normalize_text, character_edits, vietnamese_error_group
except ImportError:
    import vietnamese as vie
    from vietnamese import check_base_model as check_model, BASE_MODEL_DIR as MODEL_DIR
    from recognize import TESSERACT_PATH, recognize_image
    from metrics import edit_distance, normalize_text, character_edits, vietnamese_error_group

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT/'artifacts/ocr/vie_finetune'
FONTS = Path('C:/Windows/Fonts')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(command, timeout=120):
    result = subprocess.run([str(x) for x in command], capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout,
                            env=dict(os.environ, OMP_THREAD_LIMIT='1'))
    if result.returncode:
        raise RuntimeError('Lệnh thất bại: '+str(command[0])+'\n'+result.stderr[-4000:])
    return result.stdout + result.stderr


def text_pools(split):
    # Câu tạo riêng, không đọc TXT/ảnh tham chiếu của dự án để tạo nhãn train.
    if split == 'train':
        subjects=['Nhân viên','Người phụ trách','Bộ phận tiếp nhận','Đơn vị vận chuyển','Nhóm hỗ trợ','Khách hàng']
        verbs=['kiểm tra','ghi nhận','đối chiếu','xác nhận','cập nhật','theo dõi']
        objects=['thông tin giao nhận','số lượng sản phẩm','danh sách yêu cầu','kết quả kiểm kê','thời gian thực hiện','tình trạng hồ sơ']
        phrases=['thử nghiệm','thứ nhất','thủ tục','tử số','tứ giác','tự kiểm tra','kiểm định','kiềm chế']
        prefix='Nội dung cần đọc: '
    else:
        subjects=['Tổ quản lý','Nhóm kỹ thuật','Người giám sát','Đơn vị tiếp nhận']
        verbs=['rà soát','tổng hợp','tra cứu','lưu trữ']
        objects=['nội dung biên bản','kế hoạch công tác','thông báo mới','kết quả khảo sát']
        phrases=['buổi thử','thứ sáu','người thủ kho','phần tử','tứ phương','tự động','kiểm toán','chất kiềm']
        prefix='Ví dụ minh họa: '
    normal=[f'{a} {b} {c}.' for a,b,c in itertools.product(subjects,verbs,objects)]
    focus=[prefix+a+'; '+b+'.' for a,b in itertools.product(phrases,phrases) if a!=b]
    return normal, focus


def sample_texts(split, count, rng, balance_focus=False):
    normal,focus=text_pools(split)
    result=[]
    for index in range(count):
        category='focus' if index%6==5 else 'normal'
        pool=focus if category=='focus' else normal
        text=pool[index%len(pool)]
        # Chữ hoa cũng được học, nhưng không đưa nguyên tiêu đề báo cáo vào train.
        if index % 3 == 0 or (balance_focus and category == 'focus' and (index // 6) % 2 == 0):
            text=text.upper()
        result.append({'text':unicodedata.normalize('NFC',text),'category':category})
    rng.shuffle(result)
    return result


def render_line(text, font_path, rng):
    font=ImageFont.truetype(str(font_path),rng.choice([22,26,30,34,38]))
    box=font.getbbox(text)
    image=Image.new('RGB',(box[2]-box[0]+24,box[3]-box[1]+24),(250,250,250))
    ImageDraw.Draw(image).text((12-box[0],12-box[1]),text,font=font,
                               fill=rng.choice([(20,20,20),(45,40,65)]))
    image=image.rotate(rng.uniform(-1.0,1.0),Image.Resampling.BICUBIC,expand=True,fillcolor='white')
    return image.filter(ImageFilter.GaussianBlur(rng.choice([0,.2,.35])))


def box_text(text, width, height):
    # Nhãn cả dòng theo định dạng generate_line_box.py của tesstrain.
    text=unicodedata.normalize('NFC',text)
    return ''.join(f'{char} 0 0 {width} {height} 0\n' for char in text)+f'\t 0 0 {width} {height} 0\n'


def prepare(folder, train_count, val_count, balance_focus=False):
    base=check_model()
    font_sets={'train':['arial.ttf','arialbd.ttf','times.ttf','timesbd.ttf'],
               'validation':['calibri.ttf','calibrib.ttf']}
    for names in font_sets.values():
        for name in names:
            if not (FONTS/name).is_file():
                raise FileNotFoundError('Thiếu font: '+str(FONTS/name))
    folder.mkdir(parents=True,exist_ok=False)
    records=[]; rng=random.Random(20261208)
    for split,count in [('train',train_count),('validation',val_count)]:
        data=folder/split; data.mkdir()
        for index,item in enumerate(sample_texts(split,count,rng,balance_focus)):
            font=FONTS/font_sets[split][index%len(font_sets[split])]
            image=render_line(item['text'],font,rng)
            name=f'{index:05d}'; path=data/(name+'.png'); image.save(path)
            path.with_suffix('.gt.txt').write_text(item['text']+'\n',encoding='utf-8')
            path.with_suffix('.box').write_text(box_text(item['text'],*image.size),encoding='utf-8')
            records.append(dict(item,id=split+'/'+name,split=split,image=str(path.relative_to(folder)),
                                image_sha256=sha(path),font=font.name,font_sha256=sha(font)))
    train_text={r['text'].casefold() for r in records if r['split']=='train'}
    assert not train_text.intersection(r['text'].casefold() for r in records if r['split']=='validation')
    manifest={'complete':False,'kind':'Synthetic pilot, not independent real-document test',
              'policy':'Generated phrases only; disjoint train/validation phrases and font families. No report/reference images or text used in training. Unchanged Vietnamese alphabet; normal:focus 5:1.',
              'seed':20261208,'balance_focus':balance_focus,'base_model_sha256':sha(base),
              'source_sha256':sha(Path(__file__)),'records':records}
    (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    def make_lstmf(record):
        path=folder/record['image']
        log=run([TESSERACT_PATH,path,path.with_suffix(''),'--tessdata-dir',MODEL_DIR,'-l','vie',
                 '--psm','13',TESSERACT_PATH.parent/'tessdata/configs/lstm.train'])
        if not path.with_suffix('.lstmf').is_file():
            raise RuntimeError('Không tạo được lstmf: '+str(path)+'\n'+log)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(make_lstmf,records))
    for split in font_sets:
        paths=[(folder/r['image']).with_suffix('.lstmf').resolve().as_posix() for r in records if r['split']==split]
        # Trainer đọc danh sách kiểu Unix: CRLF Windows có thể thành một phần tên file.
        (folder/(split+'.lst')).write_bytes(('\n'.join(paths)+'\n').encode('utf-8'))
    manifest['complete']=True
    (folder/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Đã tạo dữ liệu:',len(records),'dòng, nhãn tổng hợp; không phải ảnh thật.',flush=True)


def train(folder, iterations, learning_rate):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('compacted'):
        raise ValueError('Dữ liệu lượt cũ đã rút gọn; tạo lại bằng --run-name mới --stage all.')
    assert manifest['complete']
    base=check_model(); start=folder/'start.lstm'
    run([TESSERACT_PATH.parent/'combine_tessdata.exe','-e',base,start])
    checkpoints=folder/'checkpoints'; checkpoints.mkdir(exist_ok=True)
    if list(checkpoints.iterdir()):
        raise FileExistsError('Đã có checkpoint; dùng run-name mới để không ghi đè.')
    command=[TESSERACT_PATH.parent/'lstmtraining.exe','--continue_from',start,
             '--traineddata',base,'--train_listfile',folder/'train.lst',
             '--eval_listfile',folder/'validation.lst','--model_output',checkpoints/'vie_focus',
             '--learning_rate',str(learning_rate),'--max_iterations',str(iterations),
             '--target_error_rate','0.0','--debug_interval','0','--max_image_MB','512']
    (folder/'training_config.json').write_text(json.dumps({'iterations':iterations,'learning_rate':learning_rate,
                    'command':[str(x) for x in command],'base_sha256':sha(base)},indent=2),encoding='utf-8')
    print('Huấn luyện LSTM:',iterations,'vòng, learning rate',learning_rate,flush=True)
    # Log ghi ngay ra đĩa để có thể xem tiến độ trong terminal khác.
    log_path=folder/'training.log'
    if log_path.exists():
        log_path.rename(folder/'training_previous_failed.log')
    with log_path.open('w',encoding='utf-8') as log:
        process=subprocess.run([str(x) for x in command],stdout=log,stderr=subprocess.STDOUT,
                               env=dict(os.environ,OMP_THREAD_LIMIT='1'),timeout=3600)
    if process.returncode:
        raise RuntimeError('Huấn luyện thất bại; xem '+str(folder/'training.log'))
    model=folder/'model'; model.mkdir()
    run([TESSERACT_PATH.parent/'lstmtraining.exe','--stop_training',
         '--continue_from',checkpoints/'vie_focus_checkpoint','--traineddata',base,
         '--model_output',model/'vie.traineddata'])
    print('Đã xuất mô hình thử:',model/'vie.traineddata',flush=True)


def text_score(reference,prediction):
    a,b=normalize_text(reference),normalize_text(prediction)
    return {'characters':len(a),'words':len(a.split()),
            'char_errors':edit_distance(a,b),'word_errors':edit_distance(a.split(),b.split())}


def aggregate(rows):
    totals={key:sum(r[key] for r in rows) for key in ['characters','words','char_errors','word_errors']}
    totals.update(cer=totals['char_errors']/totals['characters'],wer=totals['word_errors']/totals['words'])
    return totals


def evaluate(folder):
    manifest=json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('compacted'):
        raise ValueError('Dữ liệu lượt cũ đã rút gọn; xem evaluation.json hoặc dùng --run-name mới.')
    if (folder/'evaluation.json').exists():
        raise FileExistsError('Đã có kết quả đánh giá; dùng run-name mới, không ghi đè mốc cũ.')
    validation=[r for r in manifest['records'] if r['split']=='validation']
    result={'complete':False,'scope':manifest['kind'],'records':[],
            'models':{'baseline':sha(check_model()),'adapted':sha(folder/'model/vie.traineddata')}}
    for i,record in enumerate(validation):
        path=folder/record['image']; assert sha(path)==record['image_sha256']
        row=dict(record,predictions={},scores={})
        for name,directory in [('baseline',MODEL_DIR),('adapted',folder/'model')]:
            prediction=recognize_image(path,'vie',psm=7,tessdata_dir=directory).strip()
            if not prediction:
                prediction=recognize_image(path,'vie',psm=13,tessdata_dir=directory).strip()
            row['predictions'][name]=prediction
            row['scores'][name]=text_score(record['text'],prediction)
        result['records'].append(row)
        if i%12==0:
            print('Chấm validation:',i+1,'/',len(validation),flush=True)
    result['summary']={group:{name:aggregate([r['scores'][name] for r in result['records']
                   if group=='all' or r['category']==group]) for name in ['baseline','adapted']}
                   for group in ['all','normal','focus']}
    result['complete']=len(result['records'])==len(validation)
    result['decision']='Experimental model only; no deployment/default change from synthetic scores.'
    (folder/'evaluation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    rows=''.join('<tr><td>'+html.escape(r['text'])+'</td><td>'+html.escape(r['predictions']['baseline'])+'</td><td>'+html.escape(r['predictions']['adapted'])+'</td></tr>' for r in result['records'])
    (folder/'review.html').write_text('<!doctype html><meta charset="utf-8"><style>body{font:16px system-ui;margin:30px}td,th{border:1px solid #ccc;padding:10px}table{border-collapse:collapse}</style><h1>Pilot LSTM tiếng Việt</h1><p>Validation ảnh tổng hợp, câu/font khác train; không phải test tài liệu thật. Không tự đổi mô hình mặc định.</p><pre>'+html.escape(json.dumps(result['summary'],indent=2))+'</pre><table><tr><th>Nhãn</th><th>Gốc</th><th>Fine-tune</th></tr>'+rows+'</table>',encoding='utf-8')
    print(json.dumps(result['summary'],indent=2),flush=True)


OCR = ROOT / "artifacts/ocr"
PUBLIC = OCR / "vie_finetune/vie_public_pilot_20261223"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def cases():
    for row in read(OCR / "day3_20261130/prediction_manifest.json")["records"][:6]:
        yield row["id"], ROOT / "data/processed/ocr_crop_audit_20261224" / row["id"], ROOT / row["reference"]
    yield "de_thi", ROOT / "data/processed/ocr_border_20261225/de_thi", OCR / "exam_error_audit_20261225/reference_content_provisional.txt"


def fixed_order_text(lines, saved_layout):
    ids = [i for block in saved_layout["blocks"] for row in block["rows"] for i in row["line_ids"]]
    if sorted(ids) != list(range(len(lines))):
        raise ValueError("Incomplete saved reading order")
    return " ".join(lines[i]["text"] for i in ids)


def train_replay(out, gentle=False):
    rng = random.Random(20261226)
    model = vie.check_model()
    records = list(read(PUBLIC / "manifest.json")["records"])
    rng.shuffle(records)
    selected = []
    # Disjoint strata, with examples of numerals and uppercase alongside ordinary lines.
    for group, count in (("upper", 48), ("digits", 48), ("regular", 96)):
        group_rows = [r for r in records if (
            "upper" if "uppercase" in r["source"] else
            "digits" if any(c.isdigit() for c in r["text"]) else "regular") == group]
        if len(group_rows) < count:
            raise ValueError("Insufficient examples in " + group)
        selected.extend(group_rows[:count])
    prepare(out / "replay", 48, 12, balance_focus=gentle)
    paths = [Path(p) for p in (out / "replay/train.lst").read_text().splitlines()]
    for r in selected:
        path = (PUBLIC / r["image"]).with_suffix(".lstmf")
        if sha(path) != r["lstmf_sha256"]:
            raise ValueError("Changed LSTMF: " + str(path))
        paths.append(path)
    rng.shuffle(paths)
    (out / "mixed.lst").write_bytes(("\n".join(p.resolve().as_posix() for p in paths) + "\n").encode())
    trainer = TESSERACT_PATH.with_name("lstmtraining.exe")
    start = out / "start.lstm"
    run([trainer.with_name("combine_tessdata.exe"), "-e", model, start])
    command = [trainer, "--continue_from", start, "--traineddata", model,
               "--train_listfile", out / "mixed.lst", "--model_output", out / "trial",
               "--learning_rate", ".00002" if gentle else ".00005", "--max_iterations", "100",
               "--target_error_rate", "0", "--debug_interval", "0", "--max_image_MB", "128"]
    write(out / "protocol.json", {"seed": 20261226, "parent_sha256": sha(model),
          "public_ids": [r["id"] for r in selected], "command": list(map(str, command)),
          "gate": "Lower CER, no extra tone/vowel/digit errors on regression, separate document evidence before promotion."})
    with (out / "training.log").open("w", encoding="utf-8") as log:
        subprocess.run(command, env=dict(os.environ, OMP_THREAD_LIMIT="1"), stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=600)
    directory = out / "model"
    directory.mkdir()
    run([trainer, "--stop_training", "--continue_from", out / "trial_checkpoint",
         "--traineddata", model, "--model_output", directory / "vie.traineddata"])


def evaluate_replay(out):
    result = {"model_sha256": sha(out / "model/vie.traineddata"), "records": []}
    for name, folder, label in cases():
        page = read(folder / "ocr.json")
        lines = page["lines"]
        reference = label.read_text(encoding="utf-8")
        before = read(OCR / "line_border_gray_20261225" / name / "ocr.json")
        if [r["polygon"] for r in before["lines"]] != [r["polygon"] for r in lines]:
            raise ValueError("Different line geometry for " + name)
        prediction = vie.recognize_vietnamese_lines(folder / "ocr_input.png", lines, out / "model")
        text = fixed_order_text(prediction, page["layout"])
        write(out / (name + ".json"), {"text": text, "lines": prediction})
        result["records"].append({"id": name, "image_sha256": sha(folder / "ocr_input.png"),
                                  "baseline": text_score(reference, before["text"]),
                                  "trial": text_score(reference, text)})
        print(name, result["records"][-1]["trial"], flush=True)
    write(out / "model_scores.json", dict(result, complete=True))


@lru_cache(maxsize=96)
def errors(reference, prediction):
    score = text_score(reference, prediction)
    return [score["char_errors"], score["word_errors"]]


def sweep_thresholds(out):
    if out.exists():
        raise FileExistsError(out)
    default = (180, 32, 90, 5)
    policies = {default}
    for axis, values in enumerate(((0, 140, 160, 200, 220, 256), (24, 40), (80, 95), (3, 8))):
        for value in values:
            policies.add(default[:axis] + (value,) + default[axis+1:])
    scores = []
    for name, folder, ref in cases():
        image = cv2.imread(str(folder / "ocr_input.png"))
        page = float(np.median(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)))
        saved = read(folder / "ocr.json")
        lines = saved["lines"]
        baseline = read(OCR / "line_border_gray_20261225" / name / "ocr.json")["text"]
        reference = ref.read_text(encoding="utf-8")
        predictions = {p: [] for p in policies}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "line.png"
            for line in lines:
                original = vie.crop_text_line(image, line["polygon"])
                cache = {}

                def recognize(crop, key, psm=7):
                    if (key, psm) not in cache:
                        cv2.imencode(".png", crop)[1].tofile(path)
                        data = recognize_image(path, "vie", psm=psm, tessdata_dir=vie.MODEL_DIR, return_details=True)
                        cache[key, psm] = data["text"].strip(), data["mean_word_confidence"]
                    return cache[key, psm]

                for policy in sorted(policies):
                    threshold, height, limit, gain = policy
                    crop, info = vie.prepare_line_border(original, page, threshold)
                    border = info["pixels"]
                    text, conf = recognize(crop, border)
                    if not text:
                        text, _ = recognize(crop, border, 13)
                    elif text.isupper() and conf is not None and conf < limit:
                        variant = vie.normalize_heading_crop(crop, border, height)
                        if variant is not None:
                            alt, score = recognize(variant, (border, height))
                            if alt and score is not None and score >= conf + gain and vie.same_base_letters(text, alt):
                                text = alt
                    predictions[policy].append(dict(line, text=text))
        for policy, rows in predictions.items():
            text = fixed_order_text(rows, saved["layout"])
            if policy == default and normalize_text(text) != normalize_text(baseline):
                raise ValueError("Default replay differs on " + name)
            scores.append({"page": name, "parameters": policy, "errors_char_word": errors(reference, text)})
        print(name, flush=True)
    write(out, {"complete": True, "model": sha(vie.check_model()), "axes":
          ["gray threshold", "ink height", "retry confidence", "minimum gain"], "scores": scores})


def public_lines():
    import pyarrow.parquet as pq

    records = read(PUBLIC / 'manifest.json')['records']
    used_text = {normalize_text(r['text']).casefold() for r in records}
    used_pixels = {r['source_pixel_sha256'] for r in records}
    for source in ('ocr_scan_vi_01', 'ocr_uppercase_vi'):
        used = {r['row_index'] for r in records if r['source'].endswith('/'+source)}
        parquet = pq.ParquetFile(ROOT/'data/raw/ocr_vi_public'/source/'train.parquet')
        rng = random.Random(20261226)
        candidates = set(rng.sample(sorted(set(range(parquet.metadata.num_rows))-used), 192))
        offset = count = 0
        for batch in parquet.iter_batches(batch_size=32, columns=['image','text']):
            for local in range(batch.num_rows):
                idx = offset + local
                if idx not in candidates:
                    continue
                text = normalize_text(batch.column('text')[local].as_py())
                buffer = batch.column('image')[local].as_py()['bytes']
                image = cv2.imdecode(np.frombuffer(buffer,np.uint8),cv2.IMREAD_COLOR)
                digest = hashlib.sha256(cv2.cvtColor(image,cv2.COLOR_BGR2RGB).tobytes()).hexdigest()
                if not text or text.casefold() in used_text or digest in used_pixels:
                    continue
                used_text.add(text.casefold())
                used_pixels.add(digest)
                h,w = image.shape[:2]
                yield source, idx, image, [[0,0],[w-1,0],[w-1,h-1],[0,h-1]], text
                count += 1
                if count == 24:
                    break
            if count == 24:
                break
            offset += batch.num_rows
        if count != 24:
            raise ValueError('Not enough examples')


def handwriting():
    image = cv2.imread(str(ROOT/'artifacts/scanner_dev/crop_guard_20261223/after_final/anh_viet.png'))
    # Manually transcribed and localized before looking at either prediction.
    for i,(box,ref) in enumerate([
        ([[231,43],[321,52],[319,72],[229,64]], 'Khái niệm'),
        ([[168,526],[396,533],[394,561],[167,552]], 'Không gian vector con'),
        ([[107,726],[322,721],[322,751],[108,755]], 'Tiêu chuẩn kiểm định')]):
        yield 'handwritten_manual', i, image, box, ref


def audit_replay(out):
    if (out/'audit.json').exists():
        raise FileExistsError(out/'audit.json')
    records = []

    def compare(group, name, ref, before, after):
        row = {'group':group, 'id':name, 'reference':ref, 'baseline':before,'trial':after}
        for label in ('baseline','trial'):
            counts = Counter(character_edits(ref,row[label]))
            groups = Counter()
            for (a,b), n in counts.items():
                groups[vietnamese_error_group(a,b)] += n
            row[label+'_groups'] = groups
            row[label+'_confusions'] = [[a,b,n] for (a,b),n in counts.most_common()]
            row[label+'_errors'] = errors(ref,row[label])
            assert sum(groups.values()) == row[label+'_errors'][0]
        records.append(row)

    for name,_,ref in cases():
        compare('six' if name != 'de_thi' else 'exam',name,ref.read_text(encoding='utf-8'),
                read(OCR/'line_border_gray_20261225'/name/'ocr.json')['text'],read(out/(name+'.json'))['text'])
    with tempfile.TemporaryDirectory() as tmp:
        for samples in (public_lines(), handwriting()):
            for group, idx, image, polygon, text in samples:
                path = Path(tmp)/'audit_line.png'
                cv2.imencode('.png',image)[1].tofile(path)
                line = {'polygon':polygon, 'text':'', 'confidence':0}
                predictions = [vie.recognize_vietnamese_lines(path,[line],directory)[0]['text']
                               for directory in (None,out/'model')]
                compare(group,idx,text,*predictions)
                records[-1]['polygon'] = polygon
                records[-1]['image_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    write(out/'audit.json', {'complete':True,'records':records})


def training_lines(path, column):
    if path.suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as stream:
            for row in itertools.islice(csv.DictReader(stream), 3000):
                for field in ("description", "requirements_text", "benefits"):
                    yield from row[field].splitlines()
        return

    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(path).iter_batches(columns=[column], batch_size=512):
        values = batch.column(0)
        if column == "translation.vi":
            values = values.field("vi")
        yield from values.to_pylist()


def build_ngram(target, extra_sources=()):
    """Đếm mỗi cụm tối đa một lần trên mỗi dòng, loại trùng giữa các nguồn."""
    seen = set()
    counts = Counter()
    vocabulary = Counter()
    sources = {}
    hashes = {}
    raw = ROOT / "data/raw/ocr_vi_public"
    inputs = [(source, raw/source/"train.parquet", "text")
              for source in ("ocr_scan_vi_01", "ocr_uppercase_vi")]
    if "iwslt" in extra_sources:
        inputs.append(("iwslt", raw/"iwslt15_train.parquet", "translation.vi"))
    if "jobs" in extra_sources:
        inputs.append(("jobs", raw/"VietJobs_sample.csv", None))
    for source, path, column in inputs:
        sources[source] = 0
        if source in extra_sources:
            hashes[source] = sha(path)
        for line in training_lines(path, column):
            sources[source] += 1
            line = normalize_text(line or "").lower()
            if not line or line in seen:
                continue
            seen.add(line)
            grams = set()
            tokens = set()
            for group in vie.context_tokens(line):
                words = [match.group() for match in group]
                tokens.update(words)
                for n in (2, 3):
                    grams.update(" ".join(words[i:i+n]) for i in range(len(words)-n+1))
            counts.update(grams)
            vocabulary.update(tokens)
    variants = {}
    for word, n in sorted(vocabulary.items()):
        if n >= 2:
            variants.setdefault(vie.accent_key(word), []).append(word)
    model = {"sources": sources, "unique_lines": len(seen), "variants": variants,
             "counts": {g:n for g,n in sorted(counts.items()) if n >= 2}}
    if hashes:
        model["extra_sha256"] = hashes
    target.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", delete=False,
                                     dir=target.parent) as tmp:
        json.dump(model, tmp, ensure_ascii=False)
    Path(tmp.name).replace(target)
    print(target, sources, len(seen), len(model["counts"]))


def evaluate_ngram(output, target):
    if output.exists():
        raise FileExistsError(output)
    model = vie.load_ngram(target, target.stat().st_mtime_ns)
    records = []
    for name, _, reference in cases():
        text = (OCR / "vie_review_20261226" / (name + "_baseline.txt")).read_text(encoding="utf8")
        label = reference.read_text(encoding="utf8")
        before = errors(label, text)
        for threshold in (0, .1, .12, .15, .18, .25, .35):
            changes = vie.suggest_accents(text, model, association=threshold)
            after = errors(label, vie.apply_suggestions(text, changes))
            records.append(dict(page=name, threshold=threshold, before=before, after=after,
                                changes=changes))
            if threshold in (.12, .18):
                print(name, before, after, [(x["original"], x["proposed"]) for x in changes], flush=True)
    write(output, dict(complete=True, model_sha256=model["sha256"], records=records))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-name')
    parser.add_argument('--stage',choices=['all','prepare','train','evaluate','replay','replay-gentle','thresholds','audit','ngram','ngram-score'],default='all')
    parser.add_argument('--train-lines',type=int,default=288)
    parser.add_argument('--validation-lines',type=int,default=72)
    parser.add_argument('--iterations',type=int,default=200)
    parser.add_argument('--learning-rate',type=float,default=.0001)
    parser.add_argument("--extra-corpus", action="append", choices=["iwslt", "jobs"], default=[])
    args=parser.parse_args()
    target = vie.NGRAM_PATH
    if args.extra_corpus:
        target = target.with_name("vie_ngram_" + "_".join(sorted(set(args.extra_corpus))) + ".json")
    if args.stage == 'ngram':
        build_ngram(target, args.extra_corpus)
        return
    if not args.run_name or not re.fullmatch(r'[A-Za-z0-9_-]+',args.run_name):
        parser.error('run-name chỉ gồm chữ/số/gạch dưới/gạch ngang.')
    if min(args.train_lines,args.validation_lines)<12 or args.iterations<1 or args.learning_rate<=0:
        parser.error('Cần ít nhất 12 dòng mỗi tập, iterations và learning-rate dương.')
    # Các bước đối chiếu dùng chung một lượt đã đặt tên, tách khỏi mô hình mặc định.
    folder = OCR / args.run_name
    if args.stage == 'ngram-score':
        evaluate_ngram(folder.with_suffix(".json"), target)
        return
    if args.stage in ('replay', 'replay-gentle'):
        folder.mkdir(exist_ok=False)
        train_replay(folder, gentle=args.stage == 'replay-gentle')
        evaluate_replay(folder)
        return
    if args.stage in ('thresholds', 'audit'):
        if not (folder / 'model_scores.json').is_file():
            parser.error('Cần chạy replay với cùng --run-name trước.')
        if args.stage == 'thresholds':
            sweep_thresholds(folder / 'thresholds.json')
        else:
            audit_replay(folder)
        return

    folder=OUTPUT/args.run_name
    if args.stage in ['all','prepare']:
        prepare(folder,args.train_lines,args.validation_lines)
    if args.stage in ['all','train']:
        train(folder,args.iterations,args.learning_rate)
    if args.stage in ['all','evaluate']:
        evaluate(folder)


if __name__=='__main__':
    main()
