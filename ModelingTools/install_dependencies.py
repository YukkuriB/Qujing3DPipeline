"""
双击运行即可安装所有工具所需的依赖库
"""
import subprocess
import sys

PACKAGES = [
    "Pillow",
    "requests",
    "openai",
    "boto3",
    "trimesh",
    "numpy",
    "tkinterdnd2",
]

def main():
    print("正在安装依赖...\n")
    for pkg in PACKAGES:
        print(f"  安装 {pkg} ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", pkg])
    print("\n全部安装完成。")
    input("按回车键关闭...")

if __name__ == "__main__":
    main()
