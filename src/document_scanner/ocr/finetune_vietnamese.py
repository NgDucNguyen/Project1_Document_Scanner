"""Pilot fine-tune LSTM: 5 dòng thường/1 dòng dấu dễ nhầm; không sửa chữ hậu kỳ."""
import argparse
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
    from .vietnamese import check_base_model as check_model, BASE_MODEL_DIR as MODEL_DIR
    from .recognize import TESSERACT_PATH, recognize_image
    from .metrics import edit_distance, normalize_text
except ImportError:
    from vietnamese import check_base_model as check_model, BASE_MODEL_DIR as MODEL_DIR
    from recognize import TESSERACT_PATH, recognize_image
    from metrics import edit_distance, normalize_text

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


def sample_texts(split, count, rng):
    normal,focus=text_pools(split)
    result=[]
    for index in range(count):
        category='focus' if index%6==5 else 'normal'
        pool=focus if category=='focus' else normal
        text=pool[index%len(pool)]
        # Chữ hoa cũng được học, nhưng không đưa nguyên tiêu đề báo cáo vào train.
        if index%3==0:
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


def prepare(folder, train_count, val_count):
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
        for index,item in enumerate(sample_texts(split,count,rng)):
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
              'seed':20261208,'base_model_sha256':sha(base),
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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-name',required=True)
    parser.add_argument('--stage',choices=['all','prepare','train','evaluate'],default='all')
    parser.add_argument('--train-lines',type=int,default=288)
    parser.add_argument('--validation-lines',type=int,default=72)
    parser.add_argument('--iterations',type=int,default=200)
    parser.add_argument('--learning-rate',type=float,default=.0001)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.run_name):
        parser.error('run-name chỉ gồm chữ/số/gạch dưới/gạch ngang.')
    if min(args.train_lines,args.validation_lines)<12 or args.iterations<1 or args.learning_rate<=0:
        parser.error('Cần ít nhất 12 dòng mỗi tập, iterations và learning-rate dương.')
    folder=OUTPUT/args.run_name
    if args.stage in ['all','prepare']:
        prepare(folder,args.train_lines,args.validation_lines)
    if args.stage in ['all','train']:
        train(folder,args.iterations,args.learning_rate)
    if args.stage in ['all','evaluate']:
        evaluate(folder)


if __name__=='__main__':
    main()
