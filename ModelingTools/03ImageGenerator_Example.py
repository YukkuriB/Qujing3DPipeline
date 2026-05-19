"""
图像生成工具集成示例

展示如何从其他Python脚本中调用03ImageGenerator工具
"""

# ========== 示例1: 导入并直接启动（不带工作目录）==========
def example1_simple_launch():
    """最简单的启动方式"""
    from importlib import import_module

    # 动态导入模块（因为文件名以数字开头）
    image_gen = import_module('03ImageGenerator')
    image_gen.launch_with_workdir()


# ========== 示例2: 启动并传入工作目录 ==========
def example2_launch_with_workdir():
    """带工作目录启动，自动加载01_Concepts中的图片"""
    from importlib import import_module

    # 设置你的项目工作目录
    project_workdir = r"C:\Projects\MyCharacter"

    # 启动图像生成工具，会自动加载工作目录下的图片
    image_gen = import_module('03ImageGenerator')
    image_gen.launch_with_workdir(workdir=project_workdir)


# ========== 示例3: 从资产管理器中调用 ==========
def example3_from_asset_manager():
    """
    模拟从02AssetManager.py中调用的场景
    当用户在资产管理器中选择某个资产时，可以打开图像生成工具
    """
    from importlib import import_module

    # 假设这是从资产管理器中获取的当前选中资产的路径
    selected_asset_path = r"C:\Projects\MyCharacter"

    print(f"打开图像生成工具，工作目录: {selected_asset_path}")

    # 启动图像生成工具
    image_gen = import_module('03ImageGenerator')
    image_gen.launch_with_workdir(workdir=selected_asset_path)


# ========== 示例4: 使用命令行方式启动 ==========
def example4_command_line():
    """
    使用命令行方式启动（在终端或其他脚本中使用）

    在命令行中执行：
    python 03ImageGenerator.py "C:/Projects/MyCharacter"
    """
    import subprocess
    import os

    # 工作目录
    project_workdir = r"C:\Projects\MyCharacter"

    # 脚本路径
    script_path = os.path.join(os.path.dirname(__file__), "03ImageGenerator.py")

    # 启动
    subprocess.Popen([
        "python",
        script_path,
        project_workdir
    ])

    print(f"已启动图像生成工具，工作目录: {project_workdir}")


# ========== 示例5: 集成到按钮点击事件 ==========
def example5_button_integration():
    """
    集成到Tkinter按钮的示例
    适用于在02AssetManager等工具中添加一个"打开图像生成器"按钮
    """
    import tkinter as tk
    from importlib import import_module

    def open_image_generator():
        """按钮点击时调用"""
        # 这里可以从其他地方获取当前工作目录
        current_workdir = r"C:\Projects\MyCharacter"

        # 启动图像生成工具
        image_gen = import_module('03ImageGenerator')
        image_gen.launch_with_workdir(workdir=current_workdir)

    # 创建测试窗口
    root = tk.Tk()
    root.title("集成示例")
    root.geometry("400x200")

    # 工作目录显示
    tk.Label(root, text="当前工作目录:", font=("Arial", 12)).pack(pady=10)
    tk.Label(root, text=r"C:\Projects\MyCharacter", fg="blue").pack(pady=5)

    # 打开图像生成器按钮
    tk.Button(
        root,
        text="🎨 打开图像生成器",
        command=open_image_generator,
        font=("Arial", 14),
        bg="#4CAF50",
        fg="white",
        padx=20,
        pady=10
    ).pack(pady=20)

    root.mainloop()


# ========== 使用说明 ==========
if __name__ == "__main__":
    print("=" * 60)
    print("03ImageGenerator 集成示例")
    print("=" * 60)
    print()
    print("本文件展示了5种集成方式：")
    print()
    print("1. example1_simple_launch()")
    print("   - 最简单的启动方式，不带工作目录")
    print()
    print("2. example2_launch_with_workdir()")
    print("   - 带工作目录启动，自动加载01_Concepts中的图片")
    print()
    print("3. example3_from_asset_manager()")
    print("   - 从资产管理器中调用的场景模拟")
    print()
    print("4. example4_command_line()")
    print("   - 使用命令行方式启动")
    print()
    print("5. example5_button_integration()")
    print("   - 集成到Tkinter按钮的示例")
    print()
    print("=" * 60)
    print()

    # 运行示例5（按钮集成示例）
    print("运行示例5: 按钮集成示例...")
    example5_button_integration()
