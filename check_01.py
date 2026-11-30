"""1회차 점검: 아래 점검 스크립트를 차례로 실행합니다.  내 my_bot 폴더에서:  python check_01.py"""
import subprocess
import sys

for name in ['check_01_뼈대.py', 'check_01_주가.py']:
    print(f"\n========== {name} ==========", flush=True)
    subprocess.run([sys.executable, name])
