import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import os
import json
import datetime
from pathlib import Path
import shutil
try:
    from PIL import Image, ImageTk
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

class AssetManager:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("曲径 - 资产管理")
        self.root.geometry("800x667")  # 高度+67px适应header
        self.root.resizable(True, True)

        # 设置窗口图标
        if PIL_AVAILABLE:
            icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
            if os.path.exists(icon_path):
                icon_image = Image.open(icon_path)
                icon_photo = ImageTk.PhotoImage(icon_image)
                self.root.iconphoto(True, icon_photo)
                self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 配置文件路径
        self.config_file = "asset_config.json"
        self.history_file = "operation_history.json"
        
        # 加载配置
        self.load_config()
        
        # 初始化变量
        last_inputs = self.config.get("last_inputs", {})
        project_value = last_inputs.get("project", "")
        if project_value not in self.config.get("projects", []):
            project_value = ""
        asset_type_value = last_inputs.get("asset_type", "")
        if asset_type_value not in self.config.get("asset_types", {}):
            asset_type_value = ""
        asset_series_value = last_inputs.get("asset_series", "")
        if asset_series_value not in self.config.get("asset_series", []):
            asset_series_value = ""
        base_path_default = last_inputs.get("base_path") or self.config.get("default_base_path", "Assets")

        self.project_var = tk.StringVar(value=project_value)
        self.asset_type_var = tk.StringVar(value=asset_type_value)
        self.asset_series_var = tk.StringVar(value=asset_series_value)
        self.asset_name_var = tk.StringVar(value=last_inputs.get("asset_name", ""))
        self.variant_var = tk.StringVar(value=last_inputs.get("variant", ""))
        self.base_path_var = tk.StringVar(value=base_path_default)
        
        # 创建UI
        self.create_ui()
        
        # 绑定事件
        self.bind_events()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        
        self.update_preview()
        
    def load_config(self):
        """加载配置文件"""
        default_config = {
            "projects": ["LLQ", "RPG", "FPS", "MMO", "RTS"],
            "asset_types": {
                "CH": "Characters",
                "EN": "Environment",
                "PR": "Props",
                "WE": "Weapons",
                "EQ": "Equipment"
            },
            "asset_series": ["Heroes", "Enemies", "NPCs", "Bosses", "Creatures"],
            "folder_structure": [
                "01_Concepts",
                "02_HighPoly",
                "03_LowPoly",
                "04_UV",
                "05_Tex",
                "06_Archive"
            ],
            "default_base_path": "Assets",
            "unity_import_path": ""
        }
        default_config["last_inputs"] = {
            "project": "",
            "asset_type": "",
            "asset_series": "",
            "asset_name": "",
            "variant": "",
            "base_path": default_config["default_base_path"]
        }
        
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
                updated = False
                if "last_inputs" not in self.config:
                    self.config["last_inputs"] = default_config["last_inputs"].copy()
                    updated = True
                else:
                    for key, value in default_config["last_inputs"].items():
                        if key not in self.config["last_inputs"]:
                            self.config["last_inputs"][key] = value
                            updated = True
                if "default_base_path" not in self.config:
                    self.config["default_base_path"] = default_config["default_base_path"]
                    updated = True
                if "asset_series" not in self.config:
                    self.config["asset_series"] = default_config["asset_series"]
                    updated = True
                if "unity_import_path" not in self.config:
                    self.config["unity_import_path"] = default_config["unity_import_path"]
                    updated = True
                if updated:
                    self.save_config()
            else:
                self.config = default_config
                self.save_config()
        except Exception as e:
            print(f"配置加载失败: {e}")
            self.config = default_config
    
    def save_config(self):
        """保存配置文件"""
        try:
            self._update_last_inputs()
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"配置保存失败: {e}")
    
    def _update_last_inputs(self):
        """更新最后输入记录"""
        if not hasattr(self, "project_var"):
            return

        last_inputs = self.config.setdefault("last_inputs", {})
        last_inputs["project"] = self.project_var.get()
        last_inputs["asset_type"] = self.asset_type_var.get()
        last_inputs["asset_series"] = self.asset_series_var.get()
        last_inputs["asset_name"] = self.asset_name_var.get()
        last_inputs["variant"] = self.variant_var.get()
        last_inputs["base_path"] = self.base_path_var.get() or self.config.get("default_base_path", "Assets")
    
    def create_ui(self):
        """创建用户界面"""
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="资产管理",
                              font=("Microsoft YaHei", 24, "bold"),
                              fg='#333333', bg='white')
        func_label.pack(side=tk.LEFT, padx=15, pady=15)

        # 右侧：header图片
        if PIL_AVAILABLE:
            header_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QuJingHeader.png")
            if os.path.exists(header_path):
                header_img = Image.open(header_path)
                # 缩小到原来的3/4
                new_width = int(header_img.width * 0.75)
                new_height = int(header_img.height * 0.75)
                header_img = header_img.resize((new_width, new_height), Image.LANCZOS)
                header_photo = ImageTk.PhotoImage(header_img)
                header_label = tk.Label(header_frame, image=header_photo, bg='white')
                header_label.image = header_photo  # 保持引用
                header_label.pack(side=tk.RIGHT)

        # 主框架
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 配置网格权重
        main_frame.columnconfigure(1, weight=1)
        
        # 标题
        title_label = ttk.Label(main_frame, text="3D资产命名管理工具", 
                               font=('Arial', 16, 'bold'))
        title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
        
        # 第一步：基础设置
        step1_frame = ttk.LabelFrame(main_frame, text="步骤1：基础设置", padding="10")
        step1_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        step1_frame.columnconfigure(1, weight=1)
        
        # 基础路径
        ttk.Label(step1_frame, text="基础路径:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        path_frame = ttk.Frame(step1_frame)
        path_frame.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        path_frame.columnconfigure(0, weight=1)
        
        self.path_entry = ttk.Entry(path_frame, textvariable=self.base_path_var)
        self.path_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))
        
        ttk.Button(path_frame, text="浏览", command=self.browse_path).grid(row=0, column=1)
        
        # 第二步：命名配置
        step2_frame = ttk.LabelFrame(main_frame, text="步骤2：命名配置", padding="10")
        step2_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        step2_frame.columnconfigure(1, weight=1)
        step2_frame.columnconfigure(3, weight=1)
        
        # 项目代码
        ttk.Label(step2_frame, text="项目代码:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        project_combo = ttk.Combobox(step2_frame, textvariable=self.project_var, 
                                   values=self.config["projects"], width=15)
        project_combo.grid(row=0, column=1, sticky=tk.W, padx=(0, 20))
        
        # 资产类型
        ttk.Label(step2_frame, text="资产类型:").grid(row=0, column=2, sticky=tk.W, padx=(0, 10))
        type_combo = ttk.Combobox(step2_frame, textvariable=self.asset_type_var,
                                values=list(self.config["asset_types"].keys()), width=15)
        type_combo.grid(row=0, column=3, sticky=tk.W)

        # 资产系列
        ttk.Label(step2_frame, text="资产系列:").grid(row=1, column=0, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        series_combo = ttk.Combobox(step2_frame, textvariable=self.asset_series_var,
                                   values=self.config["asset_series"], width=20)
        series_combo.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(0, 20), pady=(10, 0))

        # 资产名称
        ttk.Label(step2_frame, text="资产名称:").grid(row=1, column=2, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        name_entry = ttk.Entry(step2_frame, textvariable=self.asset_name_var, width=20)
        name_entry.grid(row=1, column=3, sticky=(tk.W, tk.E), pady=(10, 0))
        
        # 变体
        ttk.Label(step2_frame, text="变体(可选):").grid(row=2, column=0, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        variant_entry = ttk.Entry(step2_frame, textvariable=self.variant_var, width=15)
        variant_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), padx=(0, 20), pady=(10, 0))
        
        # 第三步：预览和操作
        step3_frame = ttk.LabelFrame(main_frame, text="步骤3：预览和操作", padding="10")
        step3_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=5)
        step3_frame.columnconfigure(1, weight=1)
        
        # 预览区域
        ttk.Label(step3_frame, text="命名预览:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.preview_var = tk.StringVar()
        preview_entry = ttk.Entry(step3_frame, textvariable=self.preview_var, 
                                state="readonly", font=('Arial', 10, 'bold'))
        preview_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        # 完整路径预览
        ttk.Label(step3_frame, text="完整路径:").grid(row=1, column=0, sticky=tk.W, padx=(0, 10), pady=(10, 0))
        self.full_path_var = tk.StringVar()
        path_preview = ttk.Entry(step3_frame, textvariable=self.full_path_var,
                               state="readonly", width=50)
        path_preview.grid(row=1, column=1, sticky=(tk.W, tk.E), padx=(0, 10), pady=(10, 0))
        
        # 操作按钮
        button_frame = ttk.Frame(step3_frame)
        button_frame.grid(row=2, column=0, columnspan=2, pady=20)
        
        ttk.Button(button_frame, text="创建资产结构",
                  command=self.create_asset_structure).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="批量操作",
                  command=self.batch_operations).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="搜索资产",
                  command=self.search_assets).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="资产预览",
                  command=self.preview_assets).pack(side=tk.LEFT, padx=5)
        
        # 历史记录区域
        history_frame = ttk.LabelFrame(main_frame, text="操作历史", padding="10")
        history_frame.grid(row=4, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        history_frame.columnconfigure(0, weight=1)
        history_frame.rowconfigure(0, weight=1)
        
        # 历史记录列表
        self.history_tree = ttk.Treeview(history_frame, columns=("time", "operation", "path"), 
                                       show="headings", height=8)
        self.history_tree.heading("time", text="时间")
        self.history_tree.heading("operation", text="操作")
        self.history_tree.heading("path", text="路径")
        
        self.history_tree.column("time", width=150)
        self.history_tree.column("operation", width=200)
        self.history_tree.column("path", width=400)
        
        # 滚动条
        history_scroll = ttk.Scrollbar(history_frame, orient=tk.VERTICAL, 
                                     command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scroll.set)
        
        self.history_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        history_scroll.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # 菜单栏
        self.create_menu()
        
        # 加载历史记录
        self.load_history()
    
    def create_menu(self):
        """创建菜单栏"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="导出清单", command=self.export_manifest)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.on_close)
        
        # 配置菜单
        config_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="配置", menu=config_menu)
        config_menu.add_command(label="编辑配置", command=self.edit_config)
        config_menu.add_command(label="重置配置", command=self.reset_config)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="使用说明", command=self.show_help)
        help_menu.add_command(label="关于", command=self.show_about)
    
    def bind_events(self):
        """绑定事件"""
        # 实时更新预览
        self.project_var.trace('w', self.update_preview)
        self.asset_type_var.trace('w', self.update_preview)
        self.asset_series_var.trace('w', self.update_preview)
        self.asset_name_var.trace('w', self.update_preview)
        self.variant_var.trace('w', self.update_preview)
        self.base_path_var.trace('w', self.update_preview)
    
    def on_close(self):
        """关闭窗口时保存配置"""
        self.save_config()
        self.root.quit()
        self.root.destroy()

    def refresh_ui_options(self):
        """刷新UI中的下拉框选项（配置更新后调用）"""
        try:
            # 查找并更新项目代码下拉框
            for child in self.root.winfo_children():
                self._update_combobox_recursive(child)
        except Exception as e:
            print(f"刷新UI选项失败: {e}")

    def _update_combobox_recursive(self, widget):
        """递归更新所有Combobox控件"""
        try:
            # 检查是否为Frame，递归遍历子控件
            if hasattr(widget, 'winfo_children'):
                for child in widget.winfo_children():
                    self._update_combobox_recursive(child)

            # 如果是Combobox，根据关联的变量更新值
            if isinstance(widget, ttk.Combobox):
                var = widget.cget('textvariable')
                if var:
                    var_name = str(var)
                    # 更新项目代码下拉框
                    if hasattr(self, 'project_var') and str(self.project_var) in var_name:
                        widget['values'] = self.config["projects"]
                    # 更新资产类型下拉框
                    elif hasattr(self, 'asset_type_var') and str(self.asset_type_var) in var_name:
                        widget['values'] = list(self.config["asset_types"].keys())
                    # 更新资产系列下拉框
                    elif hasattr(self, 'asset_series_var') and str(self.asset_series_var) in var_name:
                        widget['values'] = self.config.get("asset_series", [])
        except Exception as e:
            pass
    
    def update_preview(self, *args):
        """更新预览"""
        try:
            # 生成命名
            parts = []
            if self.project_var.get():
                parts.append(self.project_var.get())
            if self.asset_type_var.get():
                parts.append(self.asset_type_var.get())
            if self.asset_series_var.get():
                parts.append(self.asset_series_var.get())
            if self.asset_name_var.get():
                parts.append(self.asset_name_var.get())
            if self.variant_var.get():
                parts.append(self.variant_var.get())

            asset_name = "_".join(parts) if parts else ""
            self.preview_var.set(asset_name)

            # 生成完整路径
            if asset_name and self.asset_type_var.get() and self.asset_name_var.get():
                type_folder = self.config["asset_types"].get(self.asset_type_var.get(), "")
                # 添加资产系列层级
                if self.asset_series_var.get():
                    full_path = os.path.join(
                        self.base_path_var.get(),
                        type_folder,
                        self.asset_series_var.get(),
                        self.asset_name_var.get()
                    )
                else:
                    full_path = os.path.join(
                        self.base_path_var.get(),
                        type_folder,
                        self.asset_name_var.get()
                    )
                self.full_path_var.set(full_path)
            else:
                self.full_path_var.set("")

        except Exception as e:
            print(f"预览更新失败: {e}")
    
    def browse_path(self):
        """浏览选择路径"""
        folder = filedialog.askdirectory(initialdir=self.base_path_var.get())
        if folder:
            self.base_path_var.set(folder)
    
    def _makedirs_with_gitkeep(self, path, base_path=None):
        """创建目录并在所有新建的目录中放置 .gitkeep"""
        os.makedirs(path, exist_ok=True)
        # 从 base_path 到 path 之间的每一层都确保有 .gitkeep
        if base_path:
            rel = os.path.relpath(path, base_path)
            parts = rel.split(os.sep)
            current = base_path
            for part in parts:
                current = os.path.join(current, part)
                if os.path.isdir(current):
                    gitkeep = os.path.join(current, ".gitkeep")
                    if not os.path.exists(gitkeep):
                        open(gitkeep, 'a').close()
        else:
            gitkeep = os.path.join(path, ".gitkeep")
            if not os.path.exists(gitkeep):
                open(gitkeep, 'a').close()

    def create_asset_structure(self):
        """创建资产文件夹结构"""
        try:
            # 验证输入
            if not all([self.project_var.get(), self.asset_type_var.get(),
                       self.asset_name_var.get()]):
                messagebox.showerror("错误", "请填写项目代码、资产类型和资产名称")
                return

            # 获取路径
            base_path = self.base_path_var.get()
            type_folder = self.config["asset_types"][self.asset_type_var.get()]
            asset_folder = self.asset_name_var.get()

            # 创建完整路径（包含资产系列层级）
            if self.asset_series_var.get():
                full_path = os.path.join(base_path, type_folder, self.asset_series_var.get(), asset_folder)
            else:
                full_path = os.path.join(base_path, type_folder, asset_folder)

            # 创建主文件夹
            self._makedirs_with_gitkeep(full_path, base_path)

            # 创建子文件夹结构
            for folder in self.config["folder_structure"]:
                subfolder_path = os.path.join(full_path, folder)
                self._makedirs_with_gitkeep(subfolder_path, base_path)

            # 记录操作历史
            self.add_history("创建资产结构", full_path)

            messagebox.showinfo("成功", f"资产结构创建成功！\n路径: {full_path}")

        except Exception as e:
            messagebox.showerror("错误", f"创建失败: {str(e)}")
    
    def batch_operations(self):
        """批量操作窗口"""
        BatchWindow(self)
    
    def search_assets(self):
        """搜索资产窗口"""
        SearchWindow(self)

    def preview_assets(self):
        """资产预览窗口"""
        AssetPreviewWindow(self)
    
    def add_history(self, operation, path):
        """添加操作历史"""
        try:
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 添加到界面
            self.history_tree.insert("", 0, values=(timestamp, operation, path))
            
            # 保存到文件
            history_data = []
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)
            
            history_data.insert(0, {
                "timestamp": timestamp,
                "operation": operation,
                "path": path
            })
            
            # 只保留最近100条记录
            history_data = history_data[:100]
            
            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(history_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            print(f"历史记录保存失败: {e}")
    
    def load_history(self):
        """加载历史记录"""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    history_data = json.load(f)
                
                for record in history_data:
                    self.history_tree.insert("", tk.END, values=(
                        record["timestamp"],
                        record["operation"],
                        record["path"]
                    ))
        except Exception as e:
            print(f"历史记录加载失败: {e}")
    
    def export_manifest(self):
        """导出资产清单"""
        try:
            base_path = self.base_path_var.get()
            if not os.path.exists(base_path):
                messagebox.showerror("错误", "基础路径不存在")
                return
            
            # 扫描资产
            manifest = []
            for type_code, type_folder in self.config["asset_types"].items():
                type_path = os.path.join(base_path, type_folder)
                if os.path.exists(type_path):
                    for asset_folder in os.listdir(type_path):
                        asset_path = os.path.join(type_path, asset_folder)
                        if os.path.isdir(asset_path):
                            manifest.append({
                                "type": type_code,
                                "name": asset_folder,
                                "path": asset_path,
                                "subfolders": [f for f in os.listdir(asset_path) 
                                             if os.path.isdir(os.path.join(asset_path, f))]
                            })
            
            # 保存清单
            manifest_file = filedialog.asksaveasfilename(
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
            )
            
            if manifest_file:
                with open(manifest_file, 'w', encoding='utf-8') as f:
                    json.dump(manifest, f, ensure_ascii=False, indent=2)
                
                messagebox.showinfo("成功", f"清单已导出到: {manifest_file}")
                
        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {str(e)}")
    
    def edit_config(self):
        """编辑配置窗口"""
        ConfigWindow(self)
    
    def reset_config(self):
        """重置配置"""
        if messagebox.askyesno("确认", "确定要重置配置吗？这将恢复所有默认设置。"):
            try:
                os.remove(self.config_file)
                self.load_config()
                messagebox.showinfo("成功", "配置已重置")
            except Exception as e:
                messagebox.showerror("错误", f"重置失败: {str(e)}")
    
    def show_help(self):
        """显示帮助"""
        help_text = """
3D资产命名管理工具使用说明

1. 基础设置
   - 选择或输入基础路径（如：Assets）

2. 命名配置
   - 项目代码：选择项目（如：LLQ、RPG等）
   - 资产类型：选择类型（CH-角色、EN-环境等）
   - 资产系列：可选，用于分类管理（如：Heroes、Enemies等）
   - 资产名称：输入资产名称（如：Knight）
   - 变体：可选，输入变体信息（如：Male）

3. 预览和操作
   - 实时预览命名结果
   - 点击"创建资产结构"自动创建文件夹

命名格式：[项目]_[类型]_[系列]_[名称]_[变体]
示例：LLQ_CH_Heroes_Knight_Male

文件夹结构：
- 不使用资产系列：Assets/Characters/Knight/
- 使用资产系列：Assets/Characters/Heroes/Knight/

快捷键：
- Ctrl+N：新建资产
- Ctrl+B：批量操作
- Ctrl+F：搜索资产
        """
        
        help_window = tk.Toplevel(self.root)
        help_window.title("使用说明")
        help_window.geometry("500x400")
        
        text_widget = tk.Text(help_window, wrap=tk.WORD, padx=10, pady=10)
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert(tk.END, help_text)
        text_widget.config(state=tk.DISABLED)
    
    def show_about(self):
        """显示关于"""
        messagebox.showinfo("关于", 
                          "3D资产命名管理工具 v1.0\n\n"
                          "专为AAA游戏工作室设计\n"
                          "标准化3D资产命名和路径管理\n\n"
                          "© 2024 Asset Management Tools")
    
    def run(self):
        """运行程序"""
        self.root.mainloop()


class BatchWindow:
    """批量操作窗口"""
    def __init__(self, parent):
        self.parent = parent
        self.window = tk.Toplevel(parent.root)
        self.window.title("批量操作")
        self.window.geometry("600x400")
        self.window.transient(parent.root)
        self.window.grab_set()
        
        self.create_ui()
    
    def create_ui(self):
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 操作选择
        ttk.Label(main_frame, text="批量操作类型:").pack(anchor=tk.W)
        self.operation_var = tk.StringVar(value="rename")
        
        operations = [
            ("批量重命名", "rename"),
            ("批量创建", "create"),
            ("批量移动", "move")
        ]
        
        for text, value in operations:
            ttk.Radiobutton(main_frame, text=text, variable=self.operation_var, 
                          value=value).pack(anchor=tk.W)
        
        # 文件列表
        ttk.Label(main_frame, text="资产列表:").pack(anchor=tk.W, pady=(20, 5))
        
        list_frame = ttk.Frame(main_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)
        
        self.asset_listbox = tk.Listbox(list_frame, selectmode=tk.MULTIPLE)
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, 
                                command=self.asset_listbox.yview)
        self.asset_listbox.configure(yscrollcommand=scrollbar.set)
        
        self.asset_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="添加文件", 
                  command=self.add_files).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="执行操作", 
                  command=self.execute_batch).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="关闭", 
                  command=self.window.destroy).pack(side=tk.LEFT, padx=5)
    
    def add_files(self):
        files = filedialog.askopenfilenames()
        for file in files:
            self.asset_listbox.insert(tk.END, file)
    
    def execute_batch(self):
        selected_files = [self.asset_listbox.get(i) for i in self.asset_listbox.curselection()]
        operation = self.operation_var.get()
        
        if not selected_files:
            messagebox.showwarning("警告", "请选择要操作的文件")
            return
        
        try:
            if operation == "rename":
                self.batch_rename(selected_files)
            elif operation == "create":
                self.batch_create(selected_files)
            elif operation == "move":
                self.batch_move(selected_files)
                
            messagebox.showinfo("成功", f"批量操作完成，处理了 {len(selected_files)} 个文件")
            
        except Exception as e:
            messagebox.showerror("错误", f"批量操作失败: {str(e)}")
    
    def batch_rename(self, files):
        # 批量重命名逻辑
        for file in files:
            # 这里可以实现具体的重命名逻辑
            pass
    
    def batch_create(self, files):
        # 批量创建逻辑
        for file in files:
            # 这里可以实现具体的创建逻辑
            pass
    
    def batch_move(self, files):
        # 批量移动逻辑
        for file in files:
            # 这里可以实现具体的移动逻辑
            pass


class SearchWindow:
    """搜索窗口"""
    def __init__(self, parent):
        self.parent = parent
        self.window = tk.Toplevel(parent.root)
        self.window.title("搜索资产")
        self.window.geometry("700x500")
        self.window.transient(parent.root)
        self.window.grab_set()
        
        self.create_ui()
    
    def create_ui(self):
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 搜索条件
        search_frame = ttk.LabelFrame(main_frame, text="搜索条件", padding="10")
        search_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 关键词搜索
        ttk.Label(search_frame, text="关键词:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.keyword_var = tk.StringVar()
        ttk.Entry(search_frame, textvariable=self.keyword_var, width=30).grid(row=0, column=1, sticky=tk.W)
        
        # 类型过滤
        ttk.Label(search_frame, text="资产类型:").grid(row=0, column=2, sticky=tk.W, padx=(20, 10))
        self.search_type_var = tk.StringVar()
        type_combo = ttk.Combobox(search_frame, textvariable=self.search_type_var, 
                                values=["全部"] + list(self.parent.config["asset_types"].keys()),
                                width=15)
        type_combo.grid(row=0, column=3, sticky=tk.W)
        type_combo.set("全部")
        
        # 搜索按钮
        ttk.Button(search_frame, text="搜索", command=self.search).grid(row=0, column=4, padx=(20, 0))
        
        # 结果列表
        result_frame = ttk.LabelFrame(main_frame, text="搜索结果", padding="10")
        result_frame.pack(fill=tk.BOTH, expand=True)
        
        # 创建树形视图
        self.result_tree = ttk.Treeview(result_frame, columns=("type", "name", "path"), 
                                      show="headings")
        self.result_tree.heading("type", text="类型")
        self.result_tree.heading("name", text="名称")
        self.result_tree.heading("path", text="路径")
        
        self.result_tree.column("type", width=100)
        self.result_tree.column("name", width=200)
        self.result_tree.column("path", width=350)
        
        # 滚动条
        result_scroll = ttk.Scrollbar(result_frame, orient=tk.VERTICAL, 
                                    command=self.result_tree.yview)
        self.result_tree.configure(yscrollcommand=result_scroll.set)
        
        self.result_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        result_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 操作按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=10)
        
        ttk.Button(button_frame, text="打开位置", 
                  command=self.open_location).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="关闭", 
                  command=self.window.destroy).pack(side=tk.LEFT, padx=5)
    
    def search(self):
        """执行搜索"""
        # 清空之前的结果
        for item in self.result_tree.get_children():
            self.result_tree.delete(item)

        try:
            keyword = self.keyword_var.get().lower()
            search_type = self.search_type_var.get()
            base_path = self.parent.base_path_var.get()

            if not os.path.exists(base_path):
                messagebox.showerror("错误", "基础路径不存在")
                return

            # 搜索逻辑（支持资产系列层级）
            for type_code, type_folder in self.parent.config["asset_types"].items():
                if search_type != "全部" and search_type != type_code:
                    continue

                type_path = os.path.join(base_path, type_folder)
                if os.path.exists(type_path):
                    # 扫描资产类型文件夹下的所有项目
                    for item in os.listdir(type_path):
                        item_path = os.path.join(type_path, item)
                        if os.path.isdir(item_path):
                            # 检查是否为资产文件夹（直接在类型文件夹下）
                            if self._is_asset_folder(item_path):
                                if not keyword or keyword in item.lower():
                                    self.result_tree.insert("", tk.END, values=(
                                        type_code, item, item_path
                                    ))
                            else:
                                # 可能是资产系列文件夹，继续扫描下一层
                                for asset_folder in os.listdir(item_path):
                                    asset_path = os.path.join(item_path, asset_folder)
                                    if os.path.isdir(asset_path):
                                        if not keyword or keyword in asset_folder.lower():
                                            # 显示为 "系列/资产名称"
                                            display_name = f"{item}/{asset_folder}"
                                            self.result_tree.insert("", tk.END, values=(
                                                type_code, display_name, asset_path
                                            ))

        except Exception as e:
            messagebox.showerror("错误", f"搜索失败: {str(e)}")

    def _is_asset_folder(self, path):
        """检查是否为资产文件夹（包含标准子文件夹）"""
        try:
            items = os.listdir(path)
            folders = [item for item in items if os.path.isdir(os.path.join(path, item))]
            standard_folders = self.parent.config.get("folder_structure", [])
            if not standard_folders:
                return False
            # 如果包含至少一个标准文件夹，认为是资产文件夹
            match_count = sum(1 for sf in standard_folders if sf in folders)
            return match_count >= 1
        except:
            return False
    
    def open_location(self):
        """打开选中项的位置"""
        selection = self.result_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个项目")
            return
        
        item = self.result_tree.item(selection[0])
        path = item["values"][2]
        
        try:
            import subprocess
            import platform
            
            if platform.system() == "Windows":
                subprocess.run(["explorer", path])
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", path])
            else:  # Linux
                subprocess.run(["xdg-open", path])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开位置: {str(e)}")


class ConfigWindow:
    """配置编辑窗口"""
    def __init__(self, parent):
        self.parent = parent
        self.window = tk.Toplevel(parent.root)
        self.window.title("编辑配置")
        self.window.geometry("600x500")
        self.window.transient(parent.root)
        self.window.grab_set()
        
        # 复制配置
        self.config = self.parent.config.copy()
        
        self.create_ui()
    
    def create_ui(self):
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 创建笔记本控件
        notebook = ttk.Notebook(main_frame)
        notebook.pack(fill=tk.BOTH, expand=True)

        # 项目配置页面
        self.create_projects_tab(notebook)

        # 资产类型配置页面
        self.create_types_tab(notebook)

        # 资产系列配置页面
        self.create_series_tab(notebook)

        # 文件夹结构配置页面
        self.create_structure_tab(notebook)

        # Unity导入路径配置页面
        self.create_unity_path_tab(notebook)

        # 按钮框架
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="保存", command=self.save_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=self.window.destroy).pack(side=tk.LEFT, padx=5)
    
    def create_projects_tab(self, notebook):
        """创建项目配置标签页"""
        frame = ttk.Frame(notebook, padding="10")
        notebook.add(frame, text="项目代码")
        
        ttk.Label(frame, text="项目代码列表:").pack(anchor=tk.W)
        
        list_frame = ttk.Frame(frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.projects_listbox = tk.Listbox(list_frame)
        projects_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, 
                                      command=self.projects_listbox.yview)
        self.projects_listbox.configure(yscrollcommand=projects_scroll.set)
        
        self.projects_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        projects_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 加载项目
        for project in self.config["projects"]:
            self.projects_listbox.insert(tk.END, project)
        
        # 操作按钮
        button_frame = ttk.Frame(frame)
        button_frame.pack()
        
        self.project_entry = ttk.Entry(button_frame, width=20)
        self.project_entry.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="添加", 
                  command=self.add_project).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="删除", 
                  command=self.remove_project).pack(side=tk.LEFT, padx=5)
    
    def create_types_tab(self, notebook):
        """创建资产类型配置标签页"""
        frame = ttk.Frame(notebook, padding="10")
        notebook.add(frame, text="资产类型")

        ttk.Label(frame, text="资产类型映射:").pack(anchor=tk.W)

        # 创建树形视图
        self.types_tree = ttk.Treeview(frame, columns=("folder",), show="tree headings")
        self.types_tree.heading("#0", text="类型代码")
        self.types_tree.heading("folder", text="文件夹名称")

        self.types_tree.pack(fill=tk.BOTH, expand=True, pady=10)

        # 加载资产类型
        for code, folder in self.config["asset_types"].items():
            self.types_tree.insert("", tk.END, text=code, values=(folder,))

        # 编辑框架
        edit_frame = ttk.Frame(frame)
        edit_frame.pack(pady=10)

        ttk.Label(edit_frame, text="代码:").grid(row=0, column=0, padx=5)
        self.type_code_entry = ttk.Entry(edit_frame, width=10)
        self.type_code_entry.grid(row=0, column=1, padx=5)

        ttk.Label(edit_frame, text="文件夹:").grid(row=0, column=2, padx=5)
        self.type_folder_entry = ttk.Entry(edit_frame, width=20)
        self.type_folder_entry.grid(row=0, column=3, padx=5)

        ttk.Button(edit_frame, text="添加",
                  command=self.add_asset_type).grid(row=0, column=4, padx=5)
        ttk.Button(edit_frame, text="删除",
                  command=self.remove_asset_type).grid(row=0, column=5, padx=5)

    def create_series_tab(self, notebook):
        """创建资产系列配置标签页"""
        frame = ttk.Frame(notebook, padding="10")
        notebook.add(frame, text="资产系列")

        ttk.Label(frame, text="资产系列列表:").pack(anchor=tk.W)

        list_frame = ttk.Frame(frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)

        self.series_listbox = tk.Listbox(list_frame)
        series_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL,
                                     command=self.series_listbox.yview)
        self.series_listbox.configure(yscrollcommand=series_scroll.set)

        self.series_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        series_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # 加载资产系列
        for series in self.config.get("asset_series", []):
            self.series_listbox.insert(tk.END, series)

        # 操作按钮
        button_frame = ttk.Frame(frame)
        button_frame.pack()

        self.series_entry = ttk.Entry(button_frame, width=30)
        self.series_entry.pack(side=tk.LEFT, padx=5)

        ttk.Button(button_frame, text="添加",
                  command=self.add_series).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="删除",
                  command=self.remove_series).pack(side=tk.LEFT, padx=5)
    
    def create_structure_tab(self, notebook):
        """创建文件夹结构配置标签页"""
        frame = ttk.Frame(notebook, padding="10")
        notebook.add(frame, text="文件夹结构")
        
        ttk.Label(frame, text="子文件夹结构:").pack(anchor=tk.W)
        
        list_frame = ttk.Frame(frame)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.structure_listbox = tk.Listbox(list_frame)
        structure_scroll = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, 
                                       command=self.structure_listbox.yview)
        self.structure_listbox.configure(yscrollcommand=structure_scroll.set)
        
        self.structure_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        structure_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 加载文件夹结构
        for folder in self.config["folder_structure"]:
            self.structure_listbox.insert(tk.END, folder)
        
        # 操作按钮
        button_frame = ttk.Frame(frame)
        button_frame.pack()
        
        self.structure_entry = ttk.Entry(button_frame, width=30)
        self.structure_entry.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="添加", 
                  command=self.add_structure).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="删除", 
                  command=self.remove_structure).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="上移", 
                  command=self.move_up).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="下移", 
                  command=self.move_down).pack(side=tk.LEFT, padx=5)
    
    def add_project(self):
        """添加项目"""
        project = self.project_entry.get().strip()
        if project and project not in self.config["projects"]:
            self.config["projects"].append(project)
            self.projects_listbox.insert(tk.END, project)
            self.project_entry.delete(0, tk.END)
    
    def remove_project(self):
        """删除项目"""
        selection = self.projects_listbox.curselection()
        if selection:
            index = selection[0]
            project = self.projects_listbox.get(index)
            self.config["projects"].remove(project)
            self.projects_listbox.delete(index)
    
    def add_asset_type(self):
        """添加资产类型"""
        code = self.type_code_entry.get().strip()
        folder = self.type_folder_entry.get().strip()
        
        if code and folder:
            self.config["asset_types"][code] = folder
            self.types_tree.insert("", tk.END, text=code, values=(folder,))
            self.type_code_entry.delete(0, tk.END)
            self.type_folder_entry.delete(0, tk.END)
    
    def remove_asset_type(self):
        """删除资产类型"""
        selection = self.types_tree.selection()
        if selection:
            item = self.types_tree.item(selection[0])
            code = item["text"]
            if code in self.config["asset_types"]:
                del self.config["asset_types"][code]
            self.types_tree.delete(selection[0])

    def add_series(self):
        """添加资产系列"""
        series = self.series_entry.get().strip()
        if series and series not in self.config.get("asset_series", []):
            if "asset_series" not in self.config:
                self.config["asset_series"] = []
            self.config["asset_series"].append(series)
            self.series_listbox.insert(tk.END, series)
            self.series_entry.delete(0, tk.END)

    def remove_series(self):
        """删除资产系列"""
        selection = self.series_listbox.curselection()
        if selection:
            index = selection[0]
            series = self.series_listbox.get(index)
            if "asset_series" in self.config and series in self.config["asset_series"]:
                self.config["asset_series"].remove(series)
            self.series_listbox.delete(index)
    
    def add_structure(self):
        """添加文件夹结构"""
        folder = self.structure_entry.get().strip()
        if folder and folder not in self.config["folder_structure"]:
            self.config["folder_structure"].append(folder)
            self.structure_listbox.insert(tk.END, folder)
            self.structure_entry.delete(0, tk.END)
    
    def remove_structure(self):
        """删除文件夹结构"""
        selection = self.structure_listbox.curselection()
        if selection:
            index = selection[0]
            folder = self.structure_listbox.get(index)
            self.config["folder_structure"].remove(folder)
            self.structure_listbox.delete(index)
    
    def move_up(self):
        """上移"""
        selection = self.structure_listbox.curselection()
        if selection and selection[0] > 0:
            index = selection[0]
            # 交换列表中的位置
            self.config["folder_structure"][index], self.config["folder_structure"][index-1] = \
                self.config["folder_structure"][index-1], self.config["folder_structure"][index]
            
            # 更新界面
            self.refresh_structure_list()
            self.structure_listbox.selection_set(index-1)
    
    def move_down(self):
        """下移"""
        selection = self.structure_listbox.curselection()
        if selection and selection[0] < self.structure_listbox.size()-1:
            index = selection[0]
            # 交换列表中的位置
            self.config["folder_structure"][index], self.config["folder_structure"][index+1] = \
                self.config["folder_structure"][index+1], self.config["folder_structure"][index]
            
            # 更新界面
            self.refresh_structure_list()
            self.structure_listbox.selection_set(index+1)
    
    def refresh_structure_list(self):
        """刷新文件夹结构列表"""
        self.structure_listbox.delete(0, tk.END)
        for folder in self.config["folder_structure"]:
            self.structure_listbox.insert(tk.END, folder)

    def create_unity_path_tab(self, notebook):
        """创建Unity导入路径配置标签页"""
        frame = ttk.Frame(notebook, padding="10")
        notebook.add(frame, text="Unity导入")

        ttk.Label(frame, text="Unity项目资产导入路径:",
                 font=('Arial', 10, 'bold')).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(frame, text="设置Unity项目中用于导入3D资产的目标文件夹路径\n"
                            "例如: E:\\Project\\MyGame\\Assets\\ArtResources\\Models",
                 font=('Arial', 9), foreground="gray").pack(anchor=tk.W, pady=(0, 20))

        # 路径输入框和浏览按钮
        path_frame = ttk.Frame(frame)
        path_frame.pack(fill=tk.X, pady=10)
        path_frame.columnconfigure(0, weight=1)

        self.unity_path_var = tk.StringVar(value=self.config.get("unity_import_path", ""))

        ttk.Label(path_frame, text="导入路径:").grid(row=0, column=0, sticky=tk.W, pady=5)

        entry_frame = ttk.Frame(path_frame)
        entry_frame.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=5)
        entry_frame.columnconfigure(0, weight=1)

        self.unity_path_entry = ttk.Entry(entry_frame, textvariable=self.unity_path_var, width=60)
        self.unity_path_entry.grid(row=0, column=0, sticky=(tk.W, tk.E), padx=(0, 5))

        ttk.Button(entry_frame, text="浏览...",
                  command=self.browse_unity_path).grid(row=0, column=1)

        # 路径验证状态
        self.unity_path_status_label = ttk.Label(path_frame, text="", font=('Arial', 9))
        self.unity_path_status_label.grid(row=2, column=0, sticky=tk.W, pady=5)

        # 验证路径
        self._validate_unity_path()

        # 绑定路径变化事件
        self.unity_path_var.trace('w', lambda *args: self._validate_unity_path())

        # 说明信息
        info_frame = ttk.LabelFrame(frame, text="说明", padding="10")
        info_frame.pack(fill=tk.X, pady=20)

        info_text = (
            "• 此路径用于将建模资产导入到Unity项目中\n"
            "• 导入时会自动创建与资产结构对应的子文件夹\n"
            "• 例如：Environment\\StoneSquare 或 Environment\\Bamboo\\StoneSquare\n"
            "• 支持带资产系列的层级结构"
        )

        ttk.Label(info_frame, text=info_text, font=('Arial', 9),
                 foreground="gray").pack(anchor=tk.W)

    def browse_unity_path(self):
        """浏览Unity导入路径"""
        initial_dir = self.unity_path_var.get() or os.path.expanduser("~")
        folder = filedialog.askdirectory(
            title="选择Unity资产导入目录",
            initialdir=initial_dir
        )
        if folder:
            self.unity_path_var.set(folder)

    def _validate_unity_path(self):
        """验证Unity路径"""
        path = self.unity_path_var.get()
        if not path:
            self.unity_path_status_label.config(text="⚠️  未设置路径", foreground="orange")
        elif os.path.exists(path) and os.path.isdir(path):
            self.unity_path_status_label.config(text="✅ 路径有效", foreground="green")
        else:
            self.unity_path_status_label.config(text="❌ 路径不存在", foreground="red")
    
    def save_config(self):
        """保存配置"""
        try:
            # 保存Unity路径
            if hasattr(self, 'unity_path_var'):
                self.config["unity_import_path"] = self.unity_path_var.get()

            self.parent.config = self.config
            self.parent.save_config()
            # 刷新主界面的下拉框选项
            self.parent.refresh_ui_options()
            messagebox.showinfo("成功", "配置已保存")
            self.window.destroy()
        except Exception as e:
            messagebox.showerror("错误", f"保存失败: {str(e)}")


class AssetPreviewWindow:
    """资产预览窗口"""
    def __init__(self, parent):
        self.parent = parent
        self.window = tk.Toplevel(parent.root)
        self.window.title("资产预览 - 文件夹树结构")
        self.window.geometry("900x650")
        self.window.transient(parent.root)
        self.window.grab_set()

        self.create_ui()
        self.load_asset_tree()

    def create_ui(self):
        """创建用户界面"""
        main_frame = ttk.Frame(self.window, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 顶部信息栏
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(info_frame, text="📂 资产树预览",
                 font=('Arial', 12, 'bold')).pack(side=tk.LEFT)

        # 刷新按钮
        ttk.Button(info_frame, text="🔄 刷新",
                  command=self.load_asset_tree).pack(side=tk.RIGHT, padx=5)

        # 图例说明
        legend_frame = ttk.LabelFrame(main_frame, text="图例说明", padding="5")
        legend_frame.pack(fill=tk.X, pady=(0, 10))

        legends = [
            ("✅ 已创建资产", "包含标准子文件夹结构的完整资产"),
            ("📂 资产系列", "包含多个资产的系列文件夹"),
            ("📁 普通文件夹", "普通文件夹,非标准资产结构"),
            ("⚠️  空文件夹", "文件夹为空,没有任何内容"),
            ("📄 有文件", "文件夹内包含文件")
        ]

        for i, (symbol, desc) in enumerate(legends):
            ttk.Label(legend_frame, text=f"{symbol}: {desc}").grid(
                row=i//2, column=i%2, sticky=tk.W, padx=10, pady=2)

        # 树形视图框架
        tree_frame = ttk.LabelFrame(main_frame, text="资产文件夹树", padding="10")
        tree_frame.pack(fill=tk.BOTH, expand=True)

        # 创建树形视图
        self.tree = ttk.Treeview(tree_frame,
                                columns=("status", "file_count", "folder_count"),
                                show="tree headings")

        self.tree.heading("#0", text="路径")
        self.tree.heading("status", text="状态")
        self.tree.heading("file_count", text="文件数")
        self.tree.heading("folder_count", text="子文件夹数")

        self.tree.column("#0", width=450)
        self.tree.column("status", width=150)
        self.tree.column("file_count", width=100, anchor=tk.CENTER)
        self.tree.column("folder_count", width=100, anchor=tk.CENTER)

        # 滚动条
        tree_scroll_y = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL,
                                     command=self.tree.yview)
        tree_scroll_x = ttk.Scrollbar(tree_frame, orient=tk.HORIZONTAL,
                                     command=self.tree.xview)
        self.tree.configure(yscrollcommand=tree_scroll_y.set,
                          xscrollcommand=tree_scroll_x.set)

        self.tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        tree_scroll_y.grid(row=0, column=1, sticky=(tk.N, tk.S))
        tree_scroll_x.grid(row=1, column=0, sticky=(tk.E, tk.W))

        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        # 统计信息框架
        stats_frame = ttk.LabelFrame(main_frame, text="统计信息", padding="10")
        stats_frame.pack(fill=tk.X, pady=(10, 0))

        self.stats_label = ttk.Label(stats_frame, text="", font=('Arial', 9))
        self.stats_label.pack()

        # 底部按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="📋 复制路径",
                  command=self.copy_path).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="🎨 资产操作",
                  command=self.open_operations).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="📁 打开位置",
                  command=self.open_location).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="💾 导出树结构",
                  command=self.export_tree).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="关闭",
                  command=self.window.destroy).pack(side=tk.LEFT, padx=5)

        # 绑定双击事件
        self.tree.bind("<Double-1>", lambda e: self.open_location())

    def load_asset_tree(self):
        """加载资产树"""
        # 清空树
        for item in self.tree.get_children():
            self.tree.delete(item)

        base_path = self.parent.base_path_var.get()

        if not os.path.exists(base_path):
            messagebox.showerror("错误", f"基础路径不存在: {base_path}")
            return

        # 统计数据
        self.stats = {
            "total_folders": 0,
            "asset_folders": 0,
            "empty_folders": 0,
            "total_files": 0
        }

        # 添加根节点
        root_node = self.tree.insert("", tk.END, text=base_path,
                                     values=("📂 根目录", "", ""), open=True)

        # 递归扫描
        self._scan_directory(base_path, root_node, is_root=True)

        # 更新统计信息
        self._update_stats()

    def _scan_directory(self, path, parent_node, is_root=False, level=0):
        """递归扫描目录"""
        try:
            items = os.listdir(path)

            # 分离文件和文件夹
            folders = []
            files = []

            for item in items:
                item_path = os.path.join(path, item)
                if os.path.isdir(item_path):
                    folders.append(item)
                else:
                    files.append(item)

            file_count = len(files)
            folder_count = len(folders)

            self.stats["total_files"] += file_count

            # 如果是根目录,按资产类型分组
            if is_root:
                for type_code, type_folder in self.parent.config["asset_types"].items():
                    type_path = os.path.join(path, type_folder)
                    if os.path.exists(type_path):
                        type_node = self.tree.insert(parent_node, tk.END,
                                                    text=f"📂 {type_folder} ({type_code})",
                                                    values=("资产类型文件夹", "", ""),
                                                    open=False)
                        self.tree.item(type_node, tags=('type_folder',))
                        self._scan_assets_in_type(type_path, type_node, type_code)
                    else:
                        # 显示缺失的类型文件夹
                        type_node = self.tree.insert(parent_node, tk.END,
                                                    text=f"❌ {type_folder} ({type_code})",
                                                    values=("未创建", "0", "0"),
                                                    open=False)
                        self.tree.item(type_node, tags=('missing',))

                # 显示其他文件夹
                other_folders = [f for f in folders
                               if f not in self.parent.config["asset_types"].values()]

                if other_folders:
                    for folder in sorted(other_folders):
                        folder_path = os.path.join(path, folder)
                        self._add_folder_node(folder_path, folder, parent_node, level+1)
            else:
                # 普通文件夹扫描
                for folder in sorted(folders):
                    folder_path = os.path.join(path, folder)
                    self._add_folder_node(folder_path, folder, parent_node, level+1)

        except PermissionError:
            self.tree.insert(parent_node, tk.END, text="❌ 权限不足",
                           values=("无法访问", "", ""))
        except Exception as e:
            self.tree.insert(parent_node, tk.END, text=f"❌ 错误: {str(e)}",
                           values=("扫描失败", "", ""))

    def _scan_assets_in_type(self, type_path, type_node, type_code):
        """扫描资产类型文件夹中的资产（支持资产系列层级）"""
        try:
            items = os.listdir(type_path)
            folders = [item for item in items
                      if os.path.isdir(os.path.join(type_path, item))]

            for folder in sorted(folders):
                folder_path = os.path.join(type_path, folder)
                is_asset = self._is_standard_asset(folder_path)

                # 统计子内容
                subfolders, subfiles = self._count_items(folder_path)

                if is_asset:
                    # 这是一个标准资产文件夹（直接在类型文件夹下）
                    status = "✅ 标准资产"
                    self.stats["asset_folders"] += 1
                    tag = 'asset'

                    if subfolders == 0 and subfiles == 0:
                        status = "⚠️  空文件夹"
                        self.stats["empty_folders"] += 1
                        tag = 'empty'

                    self.stats["total_folders"] += 1

                    folder_node = self.tree.insert(type_node, tk.END,
                                                  text=f"{folder}",
                                                  values=(status, subfiles, subfolders),
                                                  open=False)
                    self.tree.item(folder_node, tags=(tag,))

                    # 递归扫描子文件夹
                    if subfolders > 0:
                        self._scan_subfolders(folder_path, folder_node, 2)
                else:
                    # 可能是资产系列文件夹，检查子文件夹是否为资产
                    has_asset_children = False
                    if subfolders > 0:
                        for child_folder in os.listdir(folder_path):
                            child_path = os.path.join(folder_path, child_folder)
                            if os.path.isdir(child_path) and self._is_standard_asset(child_path):
                                has_asset_children = True
                                break

                    if has_asset_children:
                        # 这是一个资产系列文件夹
                        status = "📂 资产系列"
                        tag = 'series'
                    else:
                        status = "📁 普通文件夹"
                        tag = 'folder'

                    if subfolders == 0 and subfiles == 0:
                        status = "⚠️  空文件夹"
                        self.stats["empty_folders"] += 1
                        tag = 'empty'

                    self.stats["total_folders"] += 1

                    series_node = self.tree.insert(type_node, tk.END,
                                                  text=f"{folder}",
                                                  values=(status, subfiles, subfolders),
                                                  open=False)
                    self.tree.item(series_node, tags=(tag,))

                    # 如果是资产系列，扫描其中的资产
                    if has_asset_children:
                        self._scan_series_assets(folder_path, series_node)
                    elif subfolders > 0:
                        self._scan_subfolders(folder_path, series_node, 2)

        except Exception as e:
            print(f"扫描资产类型失败: {e}")

    def _scan_series_assets(self, series_path, series_node):
        """扫描资产系列文件夹中的资产"""
        try:
            items = os.listdir(series_path)
            folders = [item for item in items
                      if os.path.isdir(os.path.join(series_path, item))]

            for folder in sorted(folders):
                folder_path = os.path.join(series_path, folder)
                is_asset = self._is_standard_asset(folder_path)

                # 统计子内容
                subfolders, subfiles = self._count_items(folder_path)

                if is_asset:
                    status = "✅ 标准资产"
                    self.stats["asset_folders"] += 1
                    tag = 'asset'
                else:
                    status = "📁 普通文件夹"
                    tag = 'folder'

                if subfolders == 0 and subfiles == 0:
                    status = "⚠️  空文件夹"
                    self.stats["empty_folders"] += 1
                    tag = 'empty'

                self.stats["total_folders"] += 1

                asset_node = self.tree.insert(series_node, tk.END,
                                            text=f"{folder}",
                                            values=(status, subfiles, subfolders),
                                            open=False)
                self.tree.item(asset_node, tags=(tag,))

                # 递归扫描子文件夹
                if subfolders > 0:
                    self._scan_subfolders(folder_path, asset_node, 3)

        except Exception as e:
            print(f"扫描资产系列资产失败: {e}")

    def _add_folder_node(self, folder_path, folder_name, parent_node, level):
        """添加文件夹节点"""
        try:
            subfolders, subfiles = self._count_items(folder_path)

            self.stats["total_folders"] += 1

            if subfolders == 0 and subfiles == 0:
                status = "⚠️  空文件夹"
                self.stats["empty_folders"] += 1
                tag = 'empty'
            elif subfiles > 0:
                status = "📄 有文件"
                tag = 'has_files'
            else:
                status = "📁 普通文件夹"
                tag = 'folder'

            folder_node = self.tree.insert(parent_node, tk.END,
                                          text=folder_name,
                                          values=(status, subfiles, subfolders),
                                          open=False)
            self.tree.item(folder_node, tags=(tag,))

            # 限制递归深度
            if level < 5 and subfolders > 0:
                self._scan_subfolders(folder_path, folder_node, level+1)

        except Exception as e:
            print(f"添加文件夹节点失败: {e}")

    def _scan_subfolders(self, path, parent_node, level):
        """扫描子文件夹"""
        try:
            items = os.listdir(path)
            folders = [item for item in items
                      if os.path.isdir(os.path.join(path, item))]

            for folder in sorted(folders):
                folder_path = os.path.join(path, folder)
                self._add_folder_node(folder_path, folder, parent_node, level)

        except Exception as e:
            print(f"扫描子文件夹失败: {e}")

    def _is_standard_asset(self, path):
        """检查是否为标准资产(包含配置的子文件夹结构)"""
        try:
            items = os.listdir(path)
            folders = [item for item in items if os.path.isdir(os.path.join(path, item))]

            # 检查是否包含至少一半的标准文件夹
            standard_folders = self.parent.config.get("folder_structure", [])
            if not standard_folders:
                return False

            match_count = sum(1 for sf in standard_folders if sf in folders)

            # 如果包含超过一半的标准文件夹,认为是标准资产
            return match_count >= len(standard_folders) / 2

        except Exception as e:
            return False

    def _count_items(self, path):
        """统计文件夹中的文件和子文件夹数量"""
        try:
            items = os.listdir(path)
            folders = sum(1 for item in items
                         if os.path.isdir(os.path.join(path, item)))
            files = sum(1 for item in items
                       if os.path.isfile(os.path.join(path, item)))
            return folders, files
        except:
            return 0, 0

    def _update_stats(self):
        """更新统计信息"""
        stats_text = (
            f"总文件夹: {self.stats['total_folders']} | "
            f"标准资产: {self.stats['asset_folders']} | "
            f"空文件夹: {self.stats['empty_folders']} | "
            f"总文件: {self.stats['total_files']}"
        )
        self.stats_label.config(text=stats_text)

    def copy_path(self):
        """复制选中项的路径到剪贴板"""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个文件夹")
            return

        try:
            # 获取完整路径
            item = selection[0]
            path = self._get_full_path(item)

            if not path or not os.path.exists(path):
                messagebox.showerror("错误", "路径不存在")
                return

            # 复制到剪贴板
            self.window.clipboard_clear()
            self.window.clipboard_append(path)
            self.window.update()  # 必须调用update才能生效
            # 复制成功，不显示弹窗（减少干扰）

        except Exception as e:
            messagebox.showerror("错误", f"复制失败: {str(e)}")

    def open_operations(self):
        """打开资产操作窗口"""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个资产文件夹")
            return

        try:
            # 获取完整路径
            item = selection[0]
            path = self._get_full_path(item)

            if not path or not os.path.exists(path):
                messagebox.showerror("错误", "路径不存在")
                return

            # 检查是否为标准资产
            is_asset = self._is_standard_asset(path)

            # 打开操作窗口
            AssetOperationsWindow(self.parent, path, is_asset)

        except Exception as e:
            messagebox.showerror("错误", f"打开操作窗口失败: {str(e)}")

    def open_location(self):
        """打开选中项的位置"""
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请选择一个文件夹")
            return

        try:
            # 获取完整路径
            item = selection[0]
            path = self._get_full_path(item)

            if not path or not os.path.exists(path):
                messagebox.showerror("错误", "路径不存在")
                return

            import subprocess
            import platform

            if platform.system() == "Windows":
                subprocess.run(["explorer", path])
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", path])
            else:  # Linux
                subprocess.run(["xdg-open", path])

        except Exception as e:
            messagebox.showerror("错误", f"无法打开位置: {str(e)}")

    def _get_full_path(self, item):
        """获取树节点的完整路径"""
        try:
            # 获取节点文本
            text = self.tree.item(item, "text")

            # 如果是根节点,直接返回
            if ":" in text or text.startswith("/"):
                return text

            # 递归构建路径
            parent = self.tree.parent(item)
            if parent:
                parent_path = self._get_full_path(parent)
                # 清理节点文本(移除图标)
                clean_text = text.split("(")[0].strip()
                for icon in ["✅", "📁", "⚠️", "📄", "📂", "❌"]:
                    clean_text = clean_text.replace(icon, "").strip()
                return os.path.join(parent_path, clean_text)
            else:
                return text

        except Exception as e:
            print(f"获取路径失败: {e}")
            return None

    def export_tree(self):
        """导出树结构到文本文件"""
        try:
            file_path = filedialog.asksaveasfilename(
                defaultextension=".txt",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )

            if not file_path:
                return

            with open(file_path, 'w', encoding='utf-8') as f:
                f.write("=" * 60 + "\n")
                f.write("资产树结构导出\n")
                f.write(f"导出时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write("=" * 60 + "\n\n")

                # 写入统计信息
                f.write("统计信息:\n")
                f.write(f"- 总文件夹: {self.stats['total_folders']}\n")
                f.write(f"- 标准资产: {self.stats['asset_folders']}\n")
                f.write(f"- 空文件夹: {self.stats['empty_folders']}\n")
                f.write(f"- 总文件: {self.stats['total_files']}\n")
                f.write("\n" + "=" * 60 + "\n\n")

                # 递归写入树结构
                self._write_tree_node(f, "", 0)

            messagebox.showinfo("成功", f"树结构已导出到: {file_path}")

        except Exception as e:
            messagebox.showerror("错误", f"导出失败: {str(e)}")

    def _write_tree_node(self, file, parent_id, level):
        """递归写入树节点到文件"""
        for item in self.tree.get_children(parent_id):
            text = self.tree.item(item, "text")
            values = self.tree.item(item, "values")

            indent = "  " * level
            file.write(f"{indent}├─ {text}")

            if values:
                status, file_count, folder_count = values
                file.write(f" [{status}]")
                if file_count or folder_count:
                    file.write(f" (文件:{file_count}, 子文件夹:{folder_count})")

            file.write("\n")

            # 递归写入子节点
            self._write_tree_node(file, item, level + 1)


class AssetOperationsWindow:
    """资产操作窗口"""
    def __init__(self, parent, asset_path, is_standard_asset):
        self.parent = parent
        self.asset_path = asset_path
        self.is_standard_asset = is_standard_asset

        self.window = tk.Toplevel(parent.root)
        self.window.title("资产操作")
        self.window.geometry("600x500")
        self.window.transient(parent.root)
        self.window.grab_set()

        self.create_ui()

    def create_ui(self):
        """创建用户界面"""
        main_frame = ttk.Frame(self.window, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 15))

        ttk.Label(title_frame, text="🎨 资产操作中心",
                 font=('Arial', 14, 'bold')).pack(side=tk.LEFT)

        # 资产信息区域
        info_frame = ttk.LabelFrame(main_frame, text="资产信息", padding="10")
        info_frame.pack(fill=tk.X, pady=(0, 15))

        # 路径显示
        ttk.Label(info_frame, text="路径:", font=('Arial', 9, 'bold')).grid(
            row=0, column=0, sticky=tk.W, padx=(0, 10))

        path_text = tk.Text(info_frame, height=2, wrap=tk.WORD, font=('Arial', 9))
        path_text.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)
        path_text.insert("1.0", self.asset_path)
        path_text.config(state=tk.DISABLED, bg="#f0f0f0")

        info_frame.columnconfigure(1, weight=1)

        # 资产名称
        asset_name = os.path.basename(self.asset_path)
        ttk.Label(info_frame, text="名称:", font=('Arial', 9, 'bold')).grid(
            row=1, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        ttk.Label(info_frame, text=asset_name, font=('Arial', 9)).grid(
            row=1, column=1, sticky=tk.W, pady=(5, 0))

        # 资产类型
        asset_type = "✅ 标准资产" if self.is_standard_asset else "📁 普通文件夹"
        ttk.Label(info_frame, text="类型:", font=('Arial', 9, 'bold')).grid(
            row=2, column=0, sticky=tk.W, padx=(0, 10), pady=(5, 0))
        ttk.Label(info_frame, text=asset_type, font=('Arial', 9)).grid(
            row=2, column=1, sticky=tk.W, pady=(5, 0))

        # 操作区域
        operations_frame = ttk.LabelFrame(main_frame, text="可用操作", padding="15")
        operations_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        # 创建操作按钮网格
        operations = [
            {
                "icon": "🎨",
                "title": "启动图像生成器",
                "desc": "在此资产目录下启动AI图像生成工具",
                "command": self.launch_image_generator,
                "row": 0,
                "col": 0
            },
            {
                "icon": "🎮",
                "title": "导入到Unity",
                "desc": "将资产导入到Unity项目中",
                "command": self.import_to_unity,
                "row": 0,
                "col": 1
            },
            {
                "icon": "📋",
                "title": "复制路径",
                "desc": "复制资产路径到剪贴板",
                "command": self.copy_path,
                "row": 1,
                "col": 0
            },
            {
                "icon": "📁",
                "title": "打开文件夹",
                "desc": "在系统文件管理器中打开",
                "command": self.open_folder,
                "row": 1,
                "col": 1
            },
            {
                "icon": "📊",
                "title": "查看统计",
                "desc": "查看资产文件统计信息",
                "command": self.show_stats,
                "row": 2,
                "col": 0
            }
        ]

        for op in operations:
            self._create_operation_button(operations_frame, op)

        # 配置网格权重
        operations_frame.columnconfigure(0, weight=1)
        operations_frame.columnconfigure(1, weight=1)

        # 底部按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(pady=(0, 0))

        ttk.Button(button_frame, text="关闭",
                  command=self.window.destroy).pack()

    def _create_operation_button(self, parent, op_config):
        """创建操作按钮"""
        btn_frame = ttk.Frame(parent, relief=tk.RAISED, borderwidth=1)
        btn_frame.grid(row=op_config["row"], column=op_config["col"],
                      padx=10, pady=10, sticky=(tk.W, tk.E, tk.N, tk.S))

        # 图标和标题
        title_frame = ttk.Frame(btn_frame)
        title_frame.pack(fill=tk.X, padx=10, pady=(10, 5))

        ttk.Label(title_frame, text=op_config["icon"],
                 font=('Arial', 24)).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Label(title_frame, text=op_config["title"],
                 font=('Arial', 11, 'bold')).pack(side=tk.LEFT)

        # 描述
        ttk.Label(btn_frame, text=op_config["desc"],
                 font=('Arial', 9), foreground="gray").pack(
                     padx=10, pady=(0, 10))

        # 按钮
        ttk.Button(btn_frame, text="执行",
                  command=op_config["command"]).pack(pady=(0, 10))

    def launch_image_generator(self):
        """启动图像生成器（集成了修复的UI初始化机制）"""
        try:
            # 1. 验证路径有效性
            if not os.path.exists(self.asset_path):
                messagebox.showerror("错误", f"资产路径不存在:\n{self.asset_path}")
                return

            if not os.path.isdir(self.asset_path):
                messagebox.showerror("错误", f"路径不是有效的目录:\n{self.asset_path}")
                return

            # 2. 检查 01_Concepts 文件夹是否存在
            concepts_folder = os.path.join(self.asset_path, "01_Concepts")
            has_concepts = os.path.exists(concepts_folder)

            # 3. 显示启动提示
            if has_concepts:
                # 统计图片数量
                image_count = 0
                if os.path.isdir(concepts_folder):
                    for filename in os.listdir(concepts_folder):
                        if filename.lower().endswith(('.png', '.jpg', '.jpeg', '.gif', '.bmp')):
                            image_count += 1

                confirm_msg = (
                    f"即将启动 AI 图像生成器\n\n"
                    f"工作目录: {os.path.basename(self.asset_path)}\n"
                    f"发现 {image_count} 张参考图像（来自 01_Concepts）\n\n"
                    f"图像将自动加载到参考库中"
                )
            else:
                confirm_msg = (
                    f"即将启动 AI 图像生成器\n\n"
                    f"工作目录: {os.path.basename(self.asset_path)}\n"
                    f"提示: 未找到 01_Concepts 文件夹"
                )

            if not messagebox.askokcancel("启动图像生成器", confirm_msg):
                return

            # 4. 动态导入图像生成器模块
            try:
                from importlib import import_module
                image_gen = import_module('03ImageGenerator')

                # 5. 关闭当前操作窗口
                self.window.destroy()

                # 6. 启动图像生成器（使用修复后的 after_idle 机制）
                # 注意: ImageGeneratorApp 现在使用 after_idle + update_idletasks
                # 确保 UI 完全就绪后再加载图像，避免 "image pyimage1 doesn't exist" 错误
                image_gen.launch_with_workdir(workdir=self.asset_path)

            except ImportError as e:
                messagebox.showerror(
                    "错误",
                    f"无法导入图像生成器模块:\n{str(e)}\n\n"
                    f"请确保 03ImageGenerator.py 在同一目录下"
                )
            except Exception as e:
                messagebox.showerror("错误", f"启动图像生成器失败:\n{str(e)}")

        except Exception as e:
            messagebox.showerror("错误", f"操作失败:\n{str(e)}")

    def copy_path(self):
        """复制路径到剪贴板"""
        try:
            self.window.clipboard_clear()
            self.window.clipboard_append(self.asset_path)
            self.window.update()
            # 复制成功，不显示弹窗（减少干扰）
        except Exception as e:
            messagebox.showerror("错误", f"复制失败:\n{str(e)}")

    def open_folder(self):
        """打开文件夹"""
        try:
            import subprocess
            import platform

            if platform.system() == "Windows":
                subprocess.run(["explorer", self.asset_path])
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", self.asset_path])
            else:  # Linux
                subprocess.run(["xdg-open", self.asset_path])

        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹:\n{str(e)}")

    def show_stats(self):
        """显示统计信息"""
        try:
            # 统计文件和文件夹
            total_files = 0
            total_folders = 0
            total_size = 0

            for root, dirs, files in os.walk(self.asset_path):
                total_folders += len(dirs)
                total_files += len(files)
                for file in files:
                    try:
                        file_path = os.path.join(root, file)
                        total_size += os.path.getsize(file_path)
                    except:
                        pass

            # 转换大小
            size_str = self._format_size(total_size)

            stats_text = (
                f"资产统计信息\n"
                f"{'='*40}\n\n"
                f"路径: {self.asset_path}\n\n"
                f"文件夹数: {total_folders}\n"
                f"文件数: {total_files}\n"
                f"总大小: {size_str}\n"
            )

            messagebox.showinfo("统计信息", stats_text)

        except Exception as e:
            messagebox.showerror("错误", f"统计失败:\n{str(e)}")

    def _format_size(self, size_bytes):
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} PB"

    def _get_image_bit_depth(self, img):
        """获取图像位深度"""
        mode = img.mode
        if mode in ('1',):
            return 1
        elif mode in ('L', 'P', 'RGB', 'RGBA', 'RGBX', 'CMYK', 'YCbCr', 'LAB', 'HSV'):
            return 8
        elif mode in ('I;16', 'I;16B', 'I;16L'):
            return 16
        elif mode in ('I', 'F'):
            return 32
        else:
            # 默认返回8位
            return 8

    def import_to_unity(self):
        """导入资产到Unity项目"""
        try:
            # 1. 检查Unity导入路径是否配置
            unity_path = self.parent.config.get("unity_import_path", "")
            if not unity_path:
                messagebox.showerror(
                    "错误",
                    "未配置Unity导入路径！\n\n请先在【配置】->【编辑配置】->【Unity导入】中设置导入路径。"
                )
                return

            if not os.path.exists(unity_path):
                messagebox.showerror("错误", f"Unity导入路径不存在：\n{unity_path}")
                return

            # 2. 扫描04_UV目录找obj和fbx文件
            uv_folder = os.path.join(self.asset_path, "04_UV")
            if not os.path.exists(uv_folder):
                messagebox.showerror("错误", "未找到04_UV文件夹！\n请确保资产文件夹包含标准结构。")
                return

            model_files = []
            for filename in os.listdir(uv_folder):
                if filename.lower().endswith(('.obj', '.fbx')):
                    model_files.append(filename)

            if not model_files:
                messagebox.showerror("错误", "04_UV文件夹中未找到OBJ或FBX文件！")
                return

            # 如果有多个模型文件，让用户选择
            selected_model = None
            if len(model_files) == 1:
                selected_model = model_files[0]
            else:
                # 创建选择对话框
                selected_model = self._show_model_selection_dialog(model_files)
                if not selected_model:
                    return  # 用户取消

            model_source_path = os.path.join(uv_folder, selected_model)

            # 3. 扫描05_Tex目录找贴图文件
            tex_folder = os.path.join(self.asset_path, "05_Tex")
            texture_files = []
            texture_files_info = []  # [(filename, filepath, filesize), ...]

            if os.path.exists(tex_folder):
                texture_suffixes = ['_A', '_N', '_M', '_S', '_AO', '_E', '_R', '_D']
                image_extensions = ['.png', '.jpg', '.jpeg', '.tga', '.tif', '.tiff', '.bmp', '.exr']

                for filename in os.listdir(tex_folder):
                    name_lower = filename.lower()
                    # 检查是否是图像文件
                    is_image = any(name_lower.endswith(ext) for ext in image_extensions)
                    if not is_image:
                        continue

                    # 检查是否包含特定后缀
                    name_without_ext = os.path.splitext(filename)[0]
                    for suffix in texture_suffixes:
                        if name_without_ext.upper().endswith(suffix):
                            filepath = os.path.join(tex_folder, filename)
                            filesize = os.path.getsize(filepath)
                            texture_files.append(filename)
                            texture_files_info.append((filename, filepath, filesize))
                            break

            # 4. 解析工作目录结构
            # 提取项目代码、资产类型、资产系列、资产名称
            path_info = self._parse_asset_path(self.asset_path)
            if not path_info:
                messagebox.showerror("错误", "无法解析资产路径结构！\n请确保资产路径符合标准命名规范。")
                return

            # 5. 在Unity导入目录创建对应的目录结构
            target_folder = self._build_unity_target_path(unity_path, path_info)
            os.makedirs(target_folder, exist_ok=True)

            # 6. 复制并重命名模型文件（保持原始格式）
            model_ext = os.path.splitext(selected_model)[1]  # .obj 或 .fbx
            model_new_name = self._generate_asset_filename(path_info, model_ext)
            model_target_path = os.path.join(target_folder, model_new_name)

            shutil.copy2(model_source_path, model_target_path)
            model_size = os.path.getsize(model_target_path)

            # 7. 贴图压缩选项（如果有贴图）
            compression_settings = None
            if texture_files_info:
                # 显示压缩对话框
                compression_dialog = ImageCompressionDialog(
                    self.window,
                    texture_files_info,
                    tex_folder
                )
                compression_settings = compression_dialog.get_settings()

                # 如果用户取消，则中止导入
                if compression_settings is None:
                    # 删除已复制的模型文件
                    if os.path.exists(model_target_path):
                        os.remove(model_target_path)
                    return

            # 8. 创建Tex文件夹并复制/压缩贴图
            copied_textures = []
            compressed_textures = []  # 记录被压缩的贴图

            if texture_files:
                tex_target_folder = os.path.join(target_folder, "Tex")
                os.makedirs(tex_target_folder, exist_ok=True)

                for tex_file in texture_files:
                    tex_source = os.path.join(tex_folder, tex_file)

                    # 检查是否需要处理此文件
                    should_process = (
                        compression_settings and
                        compression_settings.get("enabled", False) and
                        tex_file in compression_settings.get("selected_files", [])
                    )

                    if should_process and PIL_AVAILABLE:
                        # 链式处理：分辨率缩放 → 位深度降低 → JPG转换
                        try:
                            original_size = os.path.getsize(tex_source)

                            # 打开图像
                            img = Image.open(tex_source)
                            original_mode = img.mode
                            processing_steps = []

                            # 步骤1: 缩小分辨率
                            if compression_settings.get("enable_resize", False):
                                scale = compression_settings.get("resize_scale", 0.5)
                                new_width = int(img.width * scale)
                                new_height = int(img.height * scale)
                                img = img.resize((new_width, new_height), Image.LANCZOS)
                                processing_steps.append(f"缩放{int(scale*100)}%")

                            # 步骤2: 降低位深度
                            if compression_settings.get("enable_bitdepth", False):
                                original_bits = self._get_image_bit_depth(img)
                                if original_bits > 8:
                                    if img.mode in ('I', 'I;16', 'I;16B', 'I;16L', 'F'):
                                        img = img.convert('L')
                                    elif img.mode in ('RGB', 'RGBA'):
                                        pass  # 已经是8位
                                    else:
                                        if 'A' in img.mode or img.mode == 'P':
                                            img = img.convert('RGBA')
                                        else:
                                            img = img.convert('RGB')
                                    processing_steps.append(f"降位深{original_bits}→8位")

                            # 步骤3: 转换为JPG
                            final_filename = tex_file
                            file_ext = os.path.splitext(tex_file)[1].lower()

                            if compression_settings.get("enable_jpg", False):
                                # 转换为RGB模式（JPG不支持透明度）
                                if img.mode in ('RGBA', 'LA', 'P'):
                                    background = Image.new('RGB', img.size, (255, 255, 255))
                                    if img.mode == 'P':
                                        img = img.convert('RGBA')
                                    if 'A' in img.mode:
                                        background.paste(img, mask=img.split()[-1])
                                    else:
                                        background.paste(img)
                                    img = background
                                elif img.mode != 'RGB':
                                    img = img.convert('RGB')

                                # 修改文件名为.jpg
                                name_without_ext = os.path.splitext(tex_file)[0]
                                final_filename = name_without_ext + '.jpg'
                                file_ext = '.jpg'
                                processing_steps.append(f"JPG{compression_settings.get('jpg_quality', 85)}%")

                            # 保存处理后的图像
                            tex_target = os.path.join(tex_target_folder, final_filename)

                            if file_ext == '.jpg' or compression_settings.get("enable_jpg", False):
                                quality = compression_settings.get("jpg_quality", 85)
                                img.save(tex_target, 'JPEG', quality=quality, optimize=True)
                            elif file_ext == '.png':
                                img.save(tex_target, 'PNG', optimize=True)
                            elif file_ext in ['.tga', '.targa']:
                                img.save(tex_target, 'TGA')
                            elif file_ext in ['.tif', '.tiff']:
                                img.save(tex_target, 'TIFF')
                            elif file_ext == '.bmp':
                                img.save(tex_target, 'BMP')
                            else:
                                # 默认保存为PNG
                                final_filename = os.path.splitext(final_filename)[0] + '.png'
                                tex_target = os.path.join(tex_target_folder, final_filename)
                                img.save(tex_target, 'PNG', optimize=True)

                            compressed_size = os.path.getsize(tex_target)

                            # 记录处理信息
                            compression_info = " + ".join(processing_steps) if processing_steps else "处理"
                            copied_textures.append({
                                "name": final_filename,
                                "size": compressed_size,
                                "original_name": tex_file,
                                "original_size": original_size,
                                "compressed": True,
                                "compression_type": compression_info
                            })

                            compressed_textures.append(tex_file)

                        except Exception as e:
                            # 处理失败，回退到直接复制
                            print(f"图像处理 {tex_file} 失败: {e}")
                            tex_target = os.path.join(tex_target_folder, tex_file)
                            shutil.copy2(tex_source, tex_target)
                            tex_size = os.path.getsize(tex_target)
                            copied_textures.append({
                                "name": tex_file,
                                "size": tex_size,
                                "compressed": False
                            })
                    else:
                        # 不需要压缩，直接复制原文件
                        tex_target = os.path.join(tex_target_folder, tex_file)
                        shutil.copy2(tex_source, tex_target)
                        tex_size = os.path.getsize(tex_target)
                        copied_textures.append({
                            "name": tex_file,
                            "size": tex_size,
                            "compressed": False
                        })

            # 9. 记录操作历史
            self.parent.add_history("导入到Unity", target_folder)

            # 10. 显示总结信息
            self._show_import_summary(
                model_new_name, model_size,
                copied_textures,
                target_folder,
                compression_settings
            )

        except Exception as e:
            messagebox.showerror("错误", f"导入失败：\n{str(e)}")

    def _show_model_selection_dialog(self, model_files):
        """显示模型文件选择对话框（支持OBJ和FBX）"""
        dialog = tk.Toplevel(self.window)
        dialog.title("选择模型文件")
        dialog.geometry("500x350")
        dialog.transient(self.window)
        dialog.grab_set()

        selected_file = [None]

        ttk.Label(dialog, text="发现多个模型文件，请选择要导入的文件：",
                 font=('Arial', 10, 'bold')).pack(pady=10, padx=10)

        # 提示信息
        ttk.Label(dialog, text="支持的格式: OBJ, FBX",
                 font=('Arial', 9), foreground="gray").pack(padx=10)

        # 创建列表框
        list_frame = ttk.Frame(dialog)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # 创建树形视图显示文件和格式
        tree = ttk.Treeview(list_frame, columns=("format",), show="tree headings")
        tree.heading("#0", text="文件名")
        tree.heading("format", text="格式")
        tree.column("format", width=80, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        for model_file in model_files:
            ext = os.path.splitext(model_file)[1].upper()
            icon = "📦"
            tree.insert("", tk.END, text=f"{icon} {model_file}", values=(ext,))

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 默认选择第一个
        if tree.get_children():
            tree.selection_set(tree.get_children()[0])

        def on_confirm():
            selection = tree.selection()
            if selection:
                item = tree.item(selection[0])
                # 从显示文本中提取文件名（去除图标）
                text = item["text"]
                filename = text.split(" ", 1)[1] if " " in text else text
                selected_file[0] = filename
            dialog.destroy()

        def on_cancel():
            dialog.destroy()

        # 按钮
        button_frame = ttk.Frame(dialog)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="确定", command=on_confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=on_cancel).pack(side=tk.LEFT, padx=5)

        # 绑定双击事件
        tree.bind("<Double-Button-1>", lambda e: on_confirm())

        dialog.wait_window()
        return selected_file[0]

    def _parse_asset_path(self, asset_path):
        """解析资产路径，提取项目代码、资产类型、资产系列、资产名称"""
        try:
            # 规范化路径
            asset_path = os.path.normpath(asset_path)
            parts = asset_path.split(os.sep)

            # 资产名称是最后一个文件夹
            asset_name = parts[-1]

            # 向上查找资产类型和系列
            asset_type_code = None
            asset_type_folder = None
            asset_series = None
            project_code = None

            # 反向遍历路径
            for i in range(len(parts) - 1, -1, -1):
                part = parts[i]

                # 检查是否是资产类型文件夹
                for code, folder in self.parent.config["asset_types"].items():
                    if part == folder:
                        asset_type_code = code
                        asset_type_folder = folder
                        # 检查是否有资产系列（在资产类型和资产名称之间）
                        if i < len(parts) - 2:
                            potential_series = parts[i + 1]
                            if potential_series != asset_name:
                                asset_series = potential_series
                        break

                # 检查是否是项目代码
                if part in self.parent.config["projects"]:
                    project_code = part
                    break

            if not asset_type_code or not asset_name:
                return None

            return {
                "project_code": project_code or "",
                "asset_type_code": asset_type_code,
                "asset_type_folder": asset_type_folder,
                "asset_series": asset_series or "",
                "asset_name": asset_name
            }

        except Exception as e:
            print(f"解析路径失败: {e}")
            return None

    def _build_unity_target_path(self, unity_base_path, path_info):
        """构建Unity目标路径"""
        # 构建路径：unity_base_path / [project_code] / asset_type_folder / [asset_series] / asset_name
        path_parts = [unity_base_path]

        if path_info["project_code"]:
            path_parts.append(path_info["project_code"])

        path_parts.append(path_info["asset_type_folder"])

        if path_info["asset_series"]:
            path_parts.append(path_info["asset_series"])

        path_parts.append(path_info["asset_name"])

        return os.path.join(*path_parts)

    def _generate_asset_filename(self, path_info, extension):
        """生成资产文件名：资产类型代码_资产系列_资产名称"""
        parts = [path_info["asset_type_code"]]

        if path_info["asset_series"]:
            parts.append(path_info["asset_series"])

        parts.append(path_info["asset_name"])

        return "_".join(parts) + extension

    def _show_import_summary(self, model_name, model_size, textures, target_folder, compression_settings=None):
        """显示导入总结"""
        summary_window = tk.Toplevel(self.window)
        summary_window.title("导入完成")
        summary_window.geometry("650x600")
        summary_window.transient(self.window)
        summary_window.grab_set()

        main_frame = ttk.Frame(summary_window, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        ttk.Label(main_frame, text="✅ 资产导入成功！",
                 font=('Arial', 14, 'bold'), foreground="green").pack(pady=(0, 10))

        # 压缩信息（如果启用了压缩）
        if compression_settings and compression_settings.get("enabled"):
            compressed_count = sum(1 for tex in textures if tex.get("compressed", False))
            if compressed_count > 0:
                compress_info_frame = ttk.Frame(main_frame)
                compress_info_frame.pack(fill=tk.X, pady=(0, 10))

                # 构建压缩方式说明
                methods = []
                if compression_settings.get("enable_resize", False):
                    scale = compression_settings.get("resize_scale", 0.5)
                    methods.append(f"缩放{int(scale*100)}%")
                if compression_settings.get("enable_bitdepth", False):
                    methods.append("降位深")
                if compression_settings.get("enable_jpg", False):
                    quality = compression_settings.get("jpg_quality", 85)
                    methods.append(f"JPG{quality}%")

                methods_str = " + ".join(methods) if methods else "处理"
                info_text = f"🎨 已处理 {compressed_count} 个贴图 ({methods_str})"

                ttk.Label(compress_info_frame,
                         text=info_text,
                         font=('Arial', 10, 'bold'),
                         foreground="blue").pack()

        # 目标路径
        path_frame = ttk.LabelFrame(main_frame, text="导入位置", padding="10")
        path_frame.pack(fill=tk.X, pady=(0, 15))

        path_text = tk.Text(path_frame, height=2, wrap=tk.WORD, font=('Arial', 9))
        path_text.pack(fill=tk.X)
        path_text.insert("1.0", target_folder)
        path_text.config(state=tk.DISABLED, bg="#f0f0f0")

        # 文件列表
        files_frame = ttk.LabelFrame(main_frame, text="已导入文件", padding="10")
        files_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        # 创建树形视图
        tree = ttk.Treeview(files_frame, columns=("size", "info"), show="tree headings", height=10)
        tree.heading("#0", text="文件名")
        tree.heading("size", text="大小")
        tree.heading("info", text="信息")
        tree.column("size", width=100, anchor=tk.E)
        tree.column("info", width=200, anchor=tk.W)

        scrollbar = ttk.Scrollbar(files_frame, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)

        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 添加模型文件
        model_ext = os.path.splitext(model_name)[1].upper()
        tree.insert("", tk.END, text=f"📦 {model_name}",
                   values=(self._format_size(model_size), f"模型文件 {model_ext}"))

        # 添加贴图文件
        if textures:
            tex_node = tree.insert("", tk.END, text=f"📁 Tex (共 {len(textures)} 个文件)")
            total_tex_size = 0
            total_original_size = 0

            for tex in textures:
                is_compressed = tex.get("compressed", False)

                if is_compressed:
                    compression_type = tex.get("compression_type", "处理")
                    original_size = tex.get("original_size", 0)
                    compressed_size = tex.get("size", 0)
                    savings = original_size - compressed_size
                    savings_percent = (savings / original_size * 100) if original_size > 0 else 0

                    info_text = f"{compression_type}: {self._format_size(original_size)} → {self._format_size(compressed_size)} (节省 {savings_percent:.1f}%)"

                    tree.insert(tex_node, tk.END,
                               text=f"  🎨 {tex['name']}",
                               values=(self._format_size(compressed_size), info_text))

                    total_tex_size += compressed_size
                    total_original_size += original_size
                else:
                    note = tex.get("note", "未压缩")
                    tree.insert(tex_node, tk.END,
                               text=f"  🖼️ {tex['name']}",
                               values=(self._format_size(tex['size']), note))
                    total_tex_size += tex['size']
                    total_original_size += tex['size']

            # 更新Tex节点显示总大小和压缩信息
            if total_original_size > total_tex_size:
                total_savings = total_original_size - total_tex_size
                total_savings_percent = (total_savings / total_original_size * 100)
                info_text = f"总节省: {self._format_size(total_savings)} ({total_savings_percent:.1f}%)"
                tree.item(tex_node, values=(self._format_size(total_tex_size), info_text))
            else:
                tree.item(tex_node, values=(self._format_size(total_tex_size), ""))

        # 统计信息
        total_files = 1 + len(textures)
        total_size = model_size + sum(tex['size'] for tex in textures)

        stats_frame = ttk.Frame(main_frame)
        stats_frame.pack(fill=tk.X, pady=(0, 15))

        ttk.Label(stats_frame,
                 text=f"总计：{total_files} 个文件，{self._format_size(total_size)}",
                 font=('Arial', 10, 'bold')).pack()

        # 按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack()

        ttk.Button(button_frame, text="打开目标文件夹",
                  command=lambda: self._open_folder_path(target_folder)).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="关闭",
                  command=summary_window.destroy).pack(side=tk.LEFT, padx=5)

    def _open_folder_path(self, path):
        """打开指定路径的文件夹"""
        try:
            import subprocess
            import platform

            if platform.system() == "Windows":
                subprocess.run(["explorer", path])
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", path])
            else:  # Linux
                subprocess.run(["xdg-open", path])
        except Exception as e:
            messagebox.showerror("错误", f"无法打开文件夹：\n{str(e)}")


class ImageCompressionDialog:
    """图像压缩对话框"""
    def __init__(self, parent, texture_files, tex_folder):
        self.parent = parent
        self.texture_files = texture_files  # [(filename, filepath, filesize), ...]
        self.tex_folder = tex_folder

        self.window = tk.Toplevel(parent)
        self.window.title("贴图压缩选项")
        self.window.geometry("700x600")
        self.window.transient(parent)
        self.window.grab_set()

        # 压缩配置
        self.compress_enabled = tk.BooleanVar(value=True)

        # 独立的压缩选项
        self.enable_resize = tk.BooleanVar(value=False)
        self.resize_scale = tk.StringVar(value="0.5")  # "0.5" 或 "0.25"
        self.enable_jpg = tk.BooleanVar(value=False)
        self.quality_var = tk.IntVar(value=85)
        self.enable_bitdepth = tk.BooleanVar(value=False)

        self.file_selections = {}  # {filename: BooleanVar}

        # 压缩结果
        self.compression_settings = None

        self.create_ui()

    def create_ui(self):
        """创建用户界面"""
        main_frame = ttk.Frame(self.window, padding="15")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 标题
        title_frame = ttk.Frame(main_frame)
        title_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(title_frame, text="🖼️ 贴图压缩设置",
                 font=('Arial', 14, 'bold')).pack(side=tk.LEFT)

        # 压缩选项框架
        options_frame = ttk.LabelFrame(main_frame, text="压缩选项（可多选）", padding="10")
        options_frame.pack(fill=tk.X, pady=(0, 15))

        # 1. 分辨率缩放选项
        resize_frame = ttk.Frame(options_frame)
        resize_frame.pack(fill=tk.X, pady=5)

        ttk.Checkbutton(resize_frame, text="✓ 缩小分辨率",
                       variable=self.enable_resize,
                       command=self._on_option_change).pack(side=tk.LEFT, padx=5)

        ttk.Label(resize_frame, text="缩放比例:").pack(side=tk.LEFT, padx=(20, 5))

        ttk.Radiobutton(resize_frame, text="0.5倍 (50%)",
                       variable=self.resize_scale,
                       value="0.5",
                       command=self._on_option_change).pack(side=tk.LEFT, padx=5)

        ttk.Radiobutton(resize_frame, text="0.25倍 (25%)",
                       variable=self.resize_scale,
                       value="0.25",
                       command=self._on_option_change).pack(side=tk.LEFT, padx=5)

        ttk.Label(resize_frame, text="（宽高各缩小）",
                 font=('Arial', 8), foreground="gray").pack(side=tk.LEFT, padx=(10, 0))

        # 2. JPG压缩选项
        jpg_frame = ttk.Frame(options_frame)
        jpg_frame.pack(fill=tk.X, pady=5)

        ttk.Checkbutton(jpg_frame, text="✓ 转换为JPG格式",
                       variable=self.enable_jpg,
                       command=self._on_option_change).pack(side=tk.LEFT, padx=5)

        ttk.Label(jpg_frame, text="（适合不需要透明通道的贴图，会丢失Alpha通道）",
                 font=('Arial', 8), foreground="gray").pack(side=tk.LEFT, padx=(10, 0))

        # JPG质量设置框架
        self.quality_frame = ttk.Frame(options_frame)
        self.quality_frame.pack(fill=tk.X, pady=(5, 10), padx=20)

        # 质量滑块
        slider_frame = ttk.Frame(self.quality_frame)
        slider_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(slider_frame, text="质量:").pack(side=tk.LEFT, padx=(0, 10))

        quality_slider = ttk.Scale(slider_frame, from_=30, to=100,
                                   variable=self.quality_var,
                                   orient=tk.HORIZONTAL,
                                   command=self._on_quality_change)
        quality_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        self.quality_label = ttk.Label(slider_frame, text="85%",
                                       font=('Arial', 10, 'bold'), width=5)
        self.quality_label.pack(side=tk.LEFT)

        # 快速选择按钮
        quick_frame = ttk.Frame(self.quality_frame)
        quick_frame.pack(fill=tk.X)

        ttk.Label(quick_frame, text="快速选择:").pack(side=tk.LEFT, padx=(0, 10))

        for quality in [60, 70, 80, 85, 90, 95]:
            ttk.Button(quick_frame, text=f"{quality}%",
                      command=lambda q=quality: self.quality_var.set(q)).pack(
                          side=tk.LEFT, padx=2)

        # 质量说明
        quality_info = ttk.Label(self.quality_frame,
                                text="💡 建议: 60-70%适合网络资产, 80-90%适合游戏资产, 95%+接近无损",
                                font=('Arial', 8), foreground="blue")
        quality_info.pack(pady=(5, 0))

        # 3. 位深度降低选项
        bitdepth_frame = ttk.Frame(options_frame)
        bitdepth_frame.pack(fill=tk.X, pady=5)

        ttk.Checkbutton(bitdepth_frame, text="✓ 降低位深度",
                       variable=self.enable_bitdepth,
                       command=self._on_option_change).pack(side=tk.LEFT, padx=5)

        ttk.Label(bitdepth_frame, text="（将64/32/16位图像转为8位，保持原格式和透明通道）",
                 font=('Arial', 8), foreground="gray").pack(side=tk.LEFT, padx=(10, 0))

        # 压缩顺序说明
        order_frame = ttk.Frame(options_frame)
        order_frame.pack(fill=tk.X, pady=(10, 5))

        ttk.Label(order_frame, text="⚙️ 处理顺序: ",
                 font=('Arial', 9, 'bold')).pack(side=tk.LEFT)
        ttk.Label(order_frame, text="1.缩小分辨率 → 2.降低位深度 → 3.转换JPG",
                 font=('Arial', 9), foreground="blue").pack(side=tk.LEFT)

        # 文件选择框架
        self.files_frame = ttk.LabelFrame(main_frame, text="选择要压缩的贴图", padding="10")
        self.files_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 15))

        # 全选/全不选按钮
        select_frame = ttk.Frame(self.files_frame)
        select_frame.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(select_frame, text="全选",
                  command=self._select_all).pack(side=tk.LEFT, padx=2)
        ttk.Button(select_frame, text="全不选",
                  command=self._deselect_all).pack(side=tk.LEFT, padx=2)
        ttk.Button(select_frame, text="仅选PNG",
                  command=self._select_png_only).pack(side=tk.LEFT, padx=2)

        # 文件列表
        list_frame = ttk.Frame(self.files_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)

        # 创建树形视图
        self.files_tree = ttk.Treeview(list_frame,
                                       columns=("size", "type"),
                                       show="tree headings",
                                       height=10)
        self.files_tree.heading("#0", text="文件名")
        self.files_tree.heading("size", text="原始大小")
        self.files_tree.heading("type", text="格式")

        self.files_tree.column("#0", width=350)
        self.files_tree.column("size", width=120, anchor=tk.E)
        self.files_tree.column("type", width=80, anchor=tk.CENTER)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL,
                                 command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scrollbar.set)

        self.files_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 加载文件列表
        self._populate_file_list()

        # 统计信息
        self.stats_frame = ttk.Frame(main_frame)
        self.stats_frame.pack(fill=tk.X, pady=(0, 15))

        self.stats_label = ttk.Label(self.stats_frame, text="",
                                     font=('Arial', 9))
        self.stats_label.pack()

        self._update_stats()

        # 按钮
        button_frame = ttk.Frame(main_frame)
        button_frame.pack()

        ttk.Button(button_frame, text="确定",
                  command=self._on_confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消",
                  command=self._on_cancel).pack(side=tk.LEFT, padx=5)

    def _populate_file_list(self):
        """填充文件列表"""
        for filename, filepath, filesize in self.texture_files:
            # 创建复选框变量
            var = tk.BooleanVar(value=True)
            self.file_selections[filename] = var

            # 获取文件扩展名
            ext = os.path.splitext(filename)[1].upper()

            # 插入到树形视图
            item_id = self.files_tree.insert("", tk.END,
                                             text=f"  {filename}",
                                             values=(self._format_size(filesize), ext))

            # 创建复选框（使用tag标记）
            self.files_tree.item(item_id, tags=(filename,))

        # 绑定点击事件切换选择
        self.files_tree.bind("<Button-1>", self._on_tree_click)

    def _on_tree_click(self, event):
        """处理树形视图点击事件"""
        region = self.files_tree.identify_region(event.x, event.y)
        if region == "tree":
            item = self.files_tree.identify_row(event.y)
            if item:
                tags = self.files_tree.item(item, "tags")
                if tags:
                    filename = tags[0]
                    if filename in self.file_selections:
                        # 切换选择状态
                        current = self.file_selections[filename].get()
                        self.file_selections[filename].set(not current)

                        # 更新显示
                        if not current:
                            self.files_tree.item(item, text=f"✓ {filename}")
                        else:
                            self.files_tree.item(item, text=f"  {filename}")

                        self._update_stats()

    def _select_all(self):
        """全选"""
        for filename, var in self.file_selections.items():
            var.set(True)
        self._refresh_file_display()
        self._update_stats()

    def _deselect_all(self):
        """全不选"""
        for filename, var in self.file_selections.items():
            var.set(False)
        self._refresh_file_display()
        self._update_stats()

    def _select_png_only(self):
        """仅选择PNG文件"""
        for filename, var in self.file_selections.items():
            is_png = filename.lower().endswith('.png')
            var.set(is_png)
        self._refresh_file_display()
        self._update_stats()

    def _refresh_file_display(self):
        """刷新文件显示"""
        for item in self.files_tree.get_children():
            tags = self.files_tree.item(item, "tags")
            if tags:
                filename = tags[0]
                if filename in self.file_selections:
                    is_selected = self.file_selections[filename].get()
                    if is_selected:
                        self.files_tree.item(item, text=f"✓ {filename}")
                    else:
                        self.files_tree.item(item, text=f"  {filename}")

    def _on_option_change(self):
        """处理压缩选项变化"""
        self._update_stats()

    def _on_quality_change(self, value):
        """处理质量滑块变化"""
        quality = int(float(value))
        self.quality_label.config(text=f"{quality}%")

    def _update_stats(self):
        """更新统计信息"""
        total_files = len(self.texture_files)
        selected_count = sum(1 for var in self.file_selections.values() if var.get())
        total_size = sum(size for _, _, size in self.texture_files)
        selected_size = sum(
            size for (filename, _, size) in self.texture_files
            if self.file_selections.get(filename, tk.BooleanVar(value=False)).get()
        )

        # 检查是否有任何压缩选项启用
        any_compression = (self.enable_resize.get() or
                          self.enable_jpg.get() or
                          self.enable_bitdepth.get())

        if any_compression and selected_count > 0:
            estimated_size = selected_size

            # 1. 分辨率缩放影响
            if self.enable_resize.get():
                scale = float(self.resize_scale.get())
                # 面积缩放是比例的平方
                estimated_size *= (scale * scale)

            # 2. 位深度降低影响（粗略估计）
            if self.enable_bitdepth.get():
                estimated_size *= 0.3  # 估计降低70%

            # 3. JPG压缩影响
            if self.enable_jpg.get():
                quality = self.quality_var.get()
                estimated_size *= (quality / 100.0)

            savings = selected_size - estimated_size
            savings_percent = (savings / selected_size * 100) if selected_size > 0 else 0

            # 构建压缩方式说明
            methods = []
            if self.enable_resize.get():
                scale = float(self.resize_scale.get())
                methods.append(f"缩放{int(scale*100)}%")
            if self.enable_bitdepth.get():
                methods.append("降位深")
            if self.enable_jpg.get():
                methods.append(f"JPG{self.quality_var.get()}%")

            methods_str = "+".join(methods) if methods else "无"

            stats_text = (
                f"总计 {total_files} 个文件 ({self._format_size(total_size)}) | "
                f"已选 {selected_count} 个 ({self._format_size(selected_size)}) | "
                f"压缩方式: {methods_str} | "
                f"预计 ~{self._format_size(estimated_size)} "
                f"(节省 ~{savings_percent:.1f}%)"
            )
        else:
            stats_text = (
                f"总计 {total_files} 个文件 ({self._format_size(total_size)}) | "
                f"已选 {selected_count} 个 ({self._format_size(selected_size)}) | "
                f"未选择压缩选项"
            )

        self.stats_label.config(text=stats_text)

    def _format_size(self, size_bytes):
        """格式化文件大小"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.2f} TB"

    def _on_confirm(self):
        """确认"""
        # 检查是否有任何压缩选项启用
        any_compression = (self.enable_resize.get() or
                          self.enable_jpg.get() or
                          self.enable_bitdepth.get())

        if any_compression:
            # 获取选中的文件
            selected_files = [
                filename for filename, var in self.file_selections.items()
                if var.get()
            ]

            self.compression_settings = {
                "enabled": True,
                "enable_resize": self.enable_resize.get(),
                "resize_scale": float(self.resize_scale.get()),
                "enable_jpg": self.enable_jpg.get(),
                "jpg_quality": self.quality_var.get(),
                "enable_bitdepth": self.enable_bitdepth.get(),
                "selected_files": selected_files
            }
        else:
            self.compression_settings = {
                "enabled": False
            }

        self.window.destroy()

    def _on_cancel(self):
        """取消"""
        self.compression_settings = None
        self.window.destroy()

    def get_settings(self):
        """获取压缩设置"""
        self.window.wait_window()
        return self.compression_settings


# 主程序入口
if __name__ == "__main__":
    app = AssetManager()
    app.run()
