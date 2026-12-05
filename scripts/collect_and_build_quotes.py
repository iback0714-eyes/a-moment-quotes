"""
(사용 중지) 예전 수집 스크립트 자리.
옛 워크플로(main.yml)가 남아 있어도 문구를 되살리지 않도록 새 빌드 스크립트로 넘깁니다.
이 파일과 .github/workflows/main.yml 은 저장소에서 지워도 됩니다.
"""
import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).resolve().parent / "build_quotes.py"), run_name="__main__")
