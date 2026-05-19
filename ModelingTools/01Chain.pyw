import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
import json
import os
import subprocess
import threading
from tkinterdnd2 import DND_FILES, TkinterDnD
import uuid
import sys
from PIL import Image, ImageTk
from datetime import datetime

class PyChainTool:
    def __init__(self):
        self.root = TkinterDnD.Tk()
        self.root.title("曲径 - 管线调度")
        self.root.geometry("1600x767")  # 高度+67px适应header
        self.root.configure(bg='#f0f0f0')

        # 设置窗口图标
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Assets", "QujingIcon.png")
        if os.path.exists(icon_path):
            icon_image = Image.open(icon_path)
            icon_photo = ImageTk.PhotoImage(icon_image)
            self.root.iconphoto(True, icon_photo)
            self._icon_photo = icon_photo  # 保持引用防止垃圾回收

        # 数据存储
        self.chains = []
        self.save_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "py_chains.json")

        # 进程管理：{item_id: [{"process": Popen, "pid": int, "start_time": str}, ...]}
        self.running_processes = {}

        self.setup_ui()
        self.load_chains()

        # 启动定时检查进程状态（每3秒）
        self.start_process_monitor()
        
    def setup_ui(self):
        # Header栏 - 67px高，白底，贯通左右
        header_frame = tk.Frame(self.root, height=67, bg='white')
        header_frame.pack(fill=tk.X, side=tk.TOP)
        header_frame.pack_propagate(False)

        # 左侧：职能文字标签
        func_label = tk.Label(header_frame, text="管线总控",
                              font=("Microsoft YaHei", 24, "bold"),
                              fg='#333333', bg='white')
        func_label.pack(side=tk.LEFT, padx=15, pady=15)

        # 右侧：header图片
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

        # 主标题
        title_label = tk.Label(self.root, text="Python文件链条管理工具", 
                              font=("Arial", 16, "bold"), bg='#f0f0f0')
        title_label.pack(pady=10)
        
        # 创建主要的分割窗口
        main_paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        main_paned.pack(fill='both', expand=True, padx=10, pady=5)
        
        # 左侧：文件链条区域
        left_frame = tk.Frame(main_paned, bg='#f0f0f0')
        main_paned.add(left_frame, weight=2)
        
        # 右侧：输出区域
        right_frame = tk.Frame(main_paned, bg='#f0f0f0')
        main_paned.add(right_frame, weight=1)
        
        self.setup_left_panel(left_frame)
        self.setup_right_panel(right_frame)
        
    def setup_left_panel(self, parent):
        # 拖拽提示区域
        self.drop_frame = tk.Frame(parent, bg='#e8e8e8', relief='ridge', bd=2)
        self.drop_frame.pack(fill='x', padx=10, pady=10)
        
        drop_label = tk.Label(self.drop_frame, text="拖拽Python文件到这里添加到链条", 
                             font=("Arial", 12), bg='#e8e8e8', fg='#666666')
        drop_label.pack(pady=20)
        
        # 绑定拖拽事件
        self.drop_frame.drop_target_register(DND_FILES)
        self.drop_frame.dnd_bind('<<Drop>>', self.on_drop)
        
        # 控制按钮区域
        button_frame = tk.Frame(parent, bg='#f0f0f0')
        button_frame.pack(fill='x', padx=10, pady=5)
        
        tk.Button(button_frame, text="添加文件", command=self.add_file,
                 bg='#4CAF50', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(button_frame, text="运行全部", command=self.run_all_files,
                 bg='#FF9800', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(button_frame, text="清空链条", command=self.clear_chain,
                 bg='#f44336', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(button_frame, text="导出链条", command=self.export_chain,
                 bg='#2196F3', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(button_frame, text="关闭所有实例", command=self.close_all_instances,
                 bg='#9C27B0', fg='white', padx=20).pack(side='left', padx=5)
        
        # 链条显示区域
        self.setup_chain_display(parent)
        
    def setup_right_panel(self, parent):
        # 输出区域标题
        output_label = tk.Label(parent, text="运行输出", font=("Arial", 12, "bold"), bg='#f0f0f0')
        output_label.pack(pady=(0, 5))
        
        # 输出控制按钮
        output_btn_frame = tk.Frame(parent, bg='#f0f0f0')
        output_btn_frame.pack(fill='x', pady=(0, 5))
        
        tk.Button(output_btn_frame, text="清空输出", command=self.clear_output,
                 bg='#6c757d', fg='white', padx=10).pack(side='left', padx=2)
        tk.Button(output_btn_frame, text="保存输出", command=self.save_output,
                 bg='#17a2b8', fg='white', padx=10).pack(side='left', padx=2)
        
        # 输出文本区域
        self.output_text = scrolledtext.ScrolledText(parent, wrap=tk.WORD, 
                                                    font=("Consolas", 9),
                                                    bg='#1e1e1e', fg='#ffffff',
                                                    insertbackground='white')
        self.output_text.pack(fill='both', expand=True, padx=5, pady=5)
        
    def setup_chain_display(self, parent):
        # 创建滚动框架
        canvas_frame = tk.Frame(parent, bg='#f0f0f0')
        canvas_frame.pack(fill='both', expand=True, padx=10, pady=10)
        
        self.canvas = tk.Canvas(canvas_frame, bg='white')
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = tk.Frame(self.canvas, bg='white')
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # 绑定鼠标滚轮
        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        
    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
    def on_drop(self, event):
        files = self.root.tk.splitlist(event.data)
        for file_path in files:
            if file_path.lower().endswith('.py'):
                self.add_to_chain(file_path)
        self.update_display()
        self.auto_save()
        
    def add_file(self):
        file_path = filedialog.askopenfilename(
            title="选择Python文件",
            filetypes=[("Python files", "*.py"), ("All files", "*.*")]
        )
        if file_path:
            self.add_to_chain(file_path)
            self.update_display()
            self.auto_save()
            
    def add_to_chain(self, file_path):
        chain_item = {
            'id': str(uuid.uuid4()),
            'index': len(self.chains) + 1,
            'file_path': file_path,
            'file_name': os.path.basename(file_path),
            'note': ''
        }
        self.chains.append(chain_item)
        
    def update_display(self):
        # 清空现有显示
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
            
        if not self.chains:
            no_files_label = tk.Label(self.scrollable_frame, text="暂无文件，请拖拽Python文件到上方区域",
                                     font=("Arial", 12), fg='#999999', bg='white')
            no_files_label.pack(pady=50)
            return
            
        # 显示链条
        for i, item in enumerate(self.chains):
            self.create_chain_item(item, i)
            
    def create_chain_item(self, item, index):
        # 主容器
        item_frame = tk.Frame(self.scrollable_frame, bg='white', relief='solid', bd=1)
        item_frame.pack(fill='x', padx=10, pady=5)
        
        # 序号和标题信息
        header_frame = tk.Frame(item_frame, bg='#f8f9fa')
        header_frame.pack(fill='x', padx=5, pady=5)
        
        # 序号
        index_label = tk.Label(header_frame, text=f"{item['index']:02d}",
                            font=("Arial", 14, "bold"), bg='#007bff', fg='white',
                            width=3, height=1)
        index_label.pack(side='left', padx=(0, 10))
        
        # 标题信息
        title_info_frame = tk.Frame(header_frame, bg='#f8f9fa')
        title_info_frame.pack(side='left', fill='x', expand=True)
        
        # 备注作为主标题（一级文字）
        title_text = item['note'].strip() if item['note'].strip() else "未设置标题"
        title_label = tk.Label(title_info_frame, text=title_text,
                            font=("Arial", 16, "bold"), bg='#f8f9fa', anchor='w', fg='#333333')
        title_label.pack(fill='x')
        
        # 文件名作为副标题（二级文字）
        file_name_label = tk.Label(title_info_frame, text=f"文件: {item['file_name']}",
                                font=("Arial", 10), fg='#666666', bg='#f8f9fa', anchor='w')
        file_name_label.pack(fill='x')
        
        # 文件路径（三级文字）
        path_label = tk.Label(title_info_frame, text=item['file_path'],
                            font=("Arial", 8), fg='#999999', bg='#f8f9fa', anchor='w')
        path_label.pack(fill='x')
        
        # 操作按钮
        btn_frame = tk.Frame(header_frame, bg='#f8f9fa')
        btn_frame.pack(side='right')
        
        # 运行按钮 - 添加的新功能
        tk.Button(btn_frame, text="▶", command=lambda: self.run_single_file(item),
                width=2, height=1, bg='#28a745', fg='white',
                font=("Arial", 10, "bold")).pack(side='left', padx=1)

        # 实例管理按钮
        instance_btn = tk.Button(btn_frame, text="📋0", command=lambda: self.show_instances_dialog(item),
                width=3, height=1, bg='#17a2b8', fg='white',
                font=("Arial", 9))
        instance_btn.pack(side='left', padx=1)
        # 保存按钮引用以便后续更新
        item['_instance_btn'] = instance_btn

        tk.Button(btn_frame, text="↑", command=lambda: self.move_up(index),
                width=2, height=1, bg='#6c757d', fg='white').pack(side='left', padx=1)
        tk.Button(btn_frame, text="↓", command=lambda: self.move_down(index),
                width=2, height=1, bg='#6c757d', fg='white').pack(side='left', padx=1)
        tk.Button(btn_frame, text="×", command=lambda: self.remove_item(index),
                width=2, height=1, bg='#dc3545', fg='white').pack(side='left', padx=1)
        
        # 备注编辑区域
        note_frame = tk.Frame(item_frame, bg='white')
        note_frame.pack(fill='x', padx=5, pady=(0, 5))
        
        note_label = tk.Label(note_frame, text="编辑标题:", font=("Arial", 10), bg='white')
        note_label.pack(anchor='w')
        
        note_text = tk.Text(note_frame, height=2, font=("Arial", 10), wrap='word')
        note_text.pack(fill='x', pady=(2, 0))
        note_text.insert('1.0', item['note'])
        
        # 绑定备注保存事件，同时更新标题显示
        def save_note(event=None):
            new_note = note_text.get('1.0', 'end-1c')
            item['note'] = new_note
            # 实时更新标题显示
            title_text = new_note.strip() if new_note.strip() else "未设置标题"
            title_label.config(text=title_text)
            self.auto_save()
            
        note_text.bind('<KeyRelease>', save_note)
        note_text.bind('<FocusOut>', save_note)

    def run_single_file(self, item):
        """运行单个Python文件并记录进程"""
        file_path = item['file_path']
        file_name = item['file_name']
        item_id = item['id']

        if not os.path.exists(file_path):
            self.append_output(f"❌ 错误: 文件不存在 - {file_path}\n", "error")
            return

        self.append_output(f"🚀 开始运行: {file_name}\n", "info")
        self.append_output(f"📁 路径: {file_path}\n", "path")
        self.append_output("-" * 50 + "\n", "separator")

        try:
            # 启动进程（不阻塞，不捕获输出以支持GUI程序）
            process = subprocess.Popen(
                [sys.executable, file_path],
                cwd=os.path.dirname(file_path) if os.path.dirname(file_path) else None
            )

            # 记录进程信息
            if item_id not in self.running_processes:
                self.running_processes[item_id] = []

            process_info = {
                "process": process,
                "pid": process.pid,
                "start_time": datetime.now().strftime("%H:%M:%S")
            }
            self.running_processes[item_id].append(process_info)

            self.append_output(f"✅ {file_name} 已启动 (PID: {process.pid})\n", "success")
            self.update_instance_button(item)

        except Exception as e:
            self.append_output(f"❌ 启动异常: {str(e)}\n", "error")

        self.append_output("=" * 50 + "\n\n", "separator")

    def update_instance_button(self, item):
        """更新实例按钮显示的数量"""
        item_id = item['id']
        count = len(self.running_processes.get(item_id, []))
        if '_instance_btn' in item:
            try:
                item['_instance_btn'].config(text=f"📋{count}")
            except tk.TclError:
                pass  # 按钮可能已被销毁

    def show_instances_dialog(self, item):
        """显示实例管理弹窗"""
        item_id = item['id']
        instances = self.running_processes.get(item_id, [])

        dialog = tk.Toplevel(self.root)
        dialog.title(f"实例管理 - {item['file_name']}")
        dialog.geometry("400x300")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        # 标题
        title_label = tk.Label(dialog, text=f"运行中的实例 ({len(instances)}个)",
                               font=("Arial", 12, "bold"))
        title_label.pack(pady=10)

        # 实例列表框架
        list_frame = tk.Frame(dialog)
        list_frame.pack(fill='both', expand=True, padx=10, pady=5)

        # 滚动条
        canvas = tk.Canvas(list_frame, bg='white')
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=canvas.yview)
        scrollable = tk.Frame(canvas, bg='white')

        scrollable.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scrollable, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        def refresh_list():
            """刷新实例列表"""
            for widget in scrollable.winfo_children():
                widget.destroy()

            current_instances = self.running_processes.get(item_id, [])
            if not current_instances:
                no_inst_label = tk.Label(scrollable, text="暂无运行中的实例",
                                         font=("Arial", 10), fg='#999999', bg='white')
                no_inst_label.pack(pady=20)
                title_label.config(text=f"运行中的实例 (0个)")
            else:
                title_label.config(text=f"运行中的实例 ({len(current_instances)}个)")
                for i, inst in enumerate(current_instances):
                    inst_frame = tk.Frame(scrollable, bg='#f8f9fa', relief='solid', bd=1)
                    inst_frame.pack(fill='x', padx=5, pady=3)

                    info_label = tk.Label(inst_frame,
                                          text=f"PID: {inst['pid']}  |  启动时间: {inst['start_time']}",
                                          font=("Arial", 10), bg='#f8f9fa')
                    info_label.pack(side='left', padx=10, pady=5)

                    close_btn = tk.Button(inst_frame, text="关闭",
                                          command=lambda idx=i: close_instance(idx),
                                          bg='#dc3545', fg='white', padx=10)
                    close_btn.pack(side='right', padx=5, pady=3)

        def close_instance(idx):
            """关闭指定实例"""
            instances = self.running_processes.get(item_id, [])
            if idx < len(instances):
                inst = instances[idx]
                try:
                    inst['process'].terminate()
                    self.append_output(f"🛑 已关闭实例 PID: {inst['pid']}\n", "info")
                except Exception as e:
                    self.append_output(f"❌ 关闭失败: {str(e)}\n", "error")
                instances.pop(idx)
                self.update_instance_button(item)
                refresh_list()

        def close_all_in_dialog():
            """关闭该脚本的所有实例"""
            instances = self.running_processes.get(item_id, [])
            for inst in instances[:]:
                try:
                    inst['process'].terminate()
                    self.append_output(f"🛑 已关闭实例 PID: {inst['pid']}\n", "info")
                except Exception:
                    pass
            self.running_processes[item_id] = []
            self.update_instance_button(item)
            refresh_list()

        refresh_list()

        # 底部按钮
        btn_frame = tk.Frame(dialog)
        btn_frame.pack(fill='x', padx=10, pady=10)

        tk.Button(btn_frame, text="全部关闭", command=close_all_in_dialog,
                  bg='#dc3545', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(btn_frame, text="刷新", command=refresh_list,
                  bg='#17a2b8', fg='white', padx=20).pack(side='left', padx=5)
        tk.Button(btn_frame, text="关闭窗口", command=dialog.destroy,
                  bg='#6c757d', fg='white', padx=20).pack(side='right', padx=5)

    def close_all_instances(self):
        """关闭所有脚本的所有实例"""
        total_closed = 0
        for item_id, instances in self.running_processes.items():
            for inst in instances[:]:
                try:
                    inst['process'].terminate()
                    total_closed += 1
                except Exception:
                    pass
        self.running_processes.clear()

        # 更新所有按钮显示
        for item in self.chains:
            self.update_instance_button(item)

        if total_closed > 0:
            self.append_output(f"🛑 已关闭所有实例 (共{total_closed}个)\n", "info")
            messagebox.showinfo("完成", f"已关闭 {total_closed} 个实例")
        else:
            messagebox.showinfo("提示", "没有运行中的实例")

    def start_process_monitor(self):
        """启动进程状态监控"""
        def check_processes():
            # 清理已结束的进程
            for item_id in list(self.running_processes.keys()):
                instances = self.running_processes[item_id]
                # 过滤掉已结束的进程
                alive_instances = []
                for inst in instances:
                    if inst['process'].poll() is None:  # 进程仍在运行
                        alive_instances.append(inst)
                self.running_processes[item_id] = alive_instances

                # 如果列表为空，删除该键
                if not alive_instances:
                    del self.running_processes[item_id]

            # 更新所有按钮
            for item in self.chains:
                self.update_instance_button(item)

            # 继续定时检查（每3秒）
            self.root.after(3000, check_processes)

        # 首次启动检查
        self.root.after(3000, check_processes)

    def run_all_files(self):
        """按顺序运行所有Python文件"""
        if not self.chains:
            messagebox.showwarning("提示", "链条为空，无文件可运行")
            return
            
        def run_all_in_thread():
            self.append_output("🔥 开始批量运行所有文件\n", "info")
            self.append_output("=" * 60 + "\n", "separator")
            
            for i, item in enumerate(self.chains):
                file_path = item['file_path']
                file_name = item['file_name']
                
                self.append_output(f"📋 [{i+1}/{len(self.chains)}] 运行: {file_name}\n", "info")
                
                if not os.path.exists(file_path):
                    self.append_output(f"❌ 错误: 文件不存在 - {file_path}\n", "error")
                    continue
                
                try:
                    process = subprocess.Popen(
                        [sys.executable, file_path],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        cwd=os.path.dirname(file_path) if os.path.dirname(file_path) else None
                    )
                    
                    stdout, stderr = process.communicate()
                    
                    if stdout:
                        self.append_output(stdout, "output")
                    
                    if stderr:
                        self.append_output(stderr, "error")
                    
                    if process.returncode == 0:
                        self.append_output(f"✅ {file_name} 完成\n", "success")
                    else:
                        self.append_output(f"❌ {file_name} 失败 (返回码: {process.returncode})\n", "error")
                        
                except Exception as e:
                    self.append_output(f"❌ 运行异常: {str(e)}\n", "error")
                
                self.append_output("-" * 40 + "\n", "separator")
            
            self.append_output("🎉 批量运行完成！\n", "success")
            self.append_output("=" * 60 + "\n\n", "separator")
        
        thread = threading.Thread(target=run_all_in_thread)
        thread.daemon = True
        thread.start()

    def append_output(self, text, msg_type="normal"):
        """向输出区域添加文本，支持不同颜色"""
        def update_text():
            self.output_text.config(state='normal')
            
            # 根据消息类型设置颜色
            colors = {
                "info": "#87CEEB",      # 天蓝色 - 信息
                "success": "#90EE90",   # 浅绿色 - 成功
                "error": "#FFB6C1",     # 浅红色 - 错误
                "output": "#FFFFFF",    # 白色 - 正常输出
                "path": "#DDA0DD",      # 紫色 - 路径
                "separator": "#808080", # 灰色 - 分隔符
                "normal": "#FFFFFF"     # 白色 - 默认
            }
            
            # 创建标签（如果不存在）
            for tag, color in colors.items():
                self.output_text.tag_config(tag, foreground=color)
            
            # 插入文本
            start_pos = self.output_text.index(tk.END)
            self.output_text.insert(tk.END, text)
            end_pos = self.output_text.index(tk.END)
            
            # 应用颜色标签
            self.output_text.tag_add(msg_type, start_pos, end_pos)
            
            # 自动滚动到底部
            self.output_text.see(tk.END)
            self.output_text.config(state='disabled')
        
        # 确保在主线程中更新UI
        self.root.after(0, update_text)

    def clear_output(self):
        """清空输出区域"""
        self.output_text.config(state='normal')
        self.output_text.delete(1.0, tk.END)
        self.output_text.config(state='disabled')

    def save_output(self):
        """保存输出内容到文件"""
        content = self.output_text.get(1.0, tk.END)
        if not content.strip():
            messagebox.showwarning("提示", "输出区域为空，无内容可保存")
            return
        
        file_path = filedialog.asksaveasfilename(
            title="保存输出内容",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("Log files", "*.log")]
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                messagebox.showinfo("成功", f"输出内容已保存到: {file_path}")
            except Exception as e:
                messagebox.showerror("错误", f"保存失败: {str(e)}")
        
    def move_up(self, index):
        if index > 0:
            self.chains[index], self.chains[index-1] = self.chains[index-1], self.chains[index]
            self.reindex_chains()
            self.update_display()
            self.auto_save()
            
    def move_down(self, index):
        if index < len(self.chains) - 1:
            self.chains[index], self.chains[index+1] = self.chains[index+1], self.chains[index]
            self.reindex_chains()
            self.update_display()
            self.auto_save()
            
    def remove_item(self, index):
        if messagebox.askyesno("确认删除", f"确定要删除 {self.chains[index]['file_name']} 吗？"):
            del self.chains[index]
            self.reindex_chains()
            self.update_display()
            self.auto_save()
            
    def reindex_chains(self):
        for i, item in enumerate(self.chains):
            item['index'] = i + 1
            
    def clear_chain(self):
        if self.chains and messagebox.askyesno("确认清空", "确定要清空所有链条吗？"):
            self.chains.clear()
            self.update_display()
            self.auto_save()
            
    def export_chain(self):
        if not self.chains:
            messagebox.showwarning("提示", "链条为空，无法导出")
            return
            
        file_path = filedialog.asksaveasfilename(
            title="导出链条",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("JSON files", "*.json")]
        )
        
        if file_path:
            try:
                if file_path.lower().endswith('.json'):
                    with open(file_path, 'w', encoding='utf-8') as f:
                        json.dump(self.chains, f, ensure_ascii=False, indent=2)
                else:
                    with open(file_path, 'w', encoding='utf-8') as f:
                        f.write("Python文件链条\n")
                        f.write("=" * 50 + "\n\n")
                        for item in self.chains:
                            f.write(f"{item['index']:02d}. {item['file_name']}\n")
                            f.write(f"    路径: {item['file_path']}\n")
                            if item['note']:
                                f.write(f"    备注: {item['note']}\n")
                            f.write("\n")
                            
                messagebox.showinfo("成功", f"链条已导出到: {file_path}")
            except Exception as e:
                messagebox.showerror("错误", f"导出失败: {str(e)}")
                
    def auto_save(self):
        try:
            # 原子写入：先写临时文件，再替换，防止写入中断导致文件清空
            tmp_file = self.save_file + ".tmp"
            with open(tmp_file, 'w', encoding='utf-8') as f:
                json.dump(self.chains, f, ensure_ascii=False, indent=2)
            # 替换原文件（Windows上需要先删除目标）
            if os.path.exists(self.save_file):
                os.replace(tmp_file, self.save_file)
            else:
                os.rename(tmp_file, self.save_file)
        except Exception as e:
            print(f"自动保存失败: {str(e)}")
            
    def load_chains(self):
        try:
            if os.path.exists(self.save_file):
                with open(self.save_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                if content:  # 防止加载空文件覆盖配置
                    data = json.loads(content)
                    if isinstance(data, list) and len(data) > 0:
                        self.chains = data
                    else:
                        print("配置文件为空数组，跳过加载")
                else:
                    print("配置文件内容为空，跳过加载")
                self.update_display()
        except Exception as e:
            print(f"加载链条失败: {str(e)}")
            
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()
        
    def on_closing(self):
        self.auto_save()
        self.root.destroy()

if __name__ == "__main__":
    app = PyChainTool()
    app.run()
