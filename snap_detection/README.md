# 环境配置

大模型给项目总结了一下需要的库：

```markdown
Python 3.8–3.11（建议 3.10）
Microsoft Visual C++ Build Tools（某些包需要编译支持）
可选：GPU + 对应 CUDA 驱动（如果要使用 CUDA 加速 torch/torchaudio）
Python 包（主要）

torch、torchaudio（与 CUDA 版本匹配或 CPU 版）
transformers、huggingface-hub
pillow（PIL）
screeninfo
pywin32
pyaudio（或通过 pipwin 安装）
pipwin（用于方便安装 pyaudio）
```

不过你也可以直接执行如下命令

记得要开管理员权限

```powershell
pip install --upgrade pip
pip install torch torchaudio transformers huggingface-hub pillow screeninfo pywin32 pipwin
pipwin install pyaudio
```

# 如何~~原神~~启动

1. 以**管理员模式**启动cmd或者powershell之类的终端（重要，否则无法控制部分软件）

2. 进入README所属的目录

3. 在终端输入python main.py

# 可能存在的问题

1. 等半天，一点动静都没有
   
   解决方法（按顺序）:
   
   1. 在终端多敲几次enter
   
   2. ctrl+c强行终止然后重新启动一次
   
   3. 把终端关了重新来一次

2. 启动了，报了两段意义不明的warning
   解决方法:
   
   1. 不解决，这个是正常的

3. 运行成功，但是中途终端没动静了
   解决方法（按顺序）：
   
   1. 攻击enter键直到它重新跑起来
   
   2. ctrl+c或者把终端关了，重新启动一次

--- 

# config.json的配置

一个config.json中，模板的举例如下：

```json
    "template1":{
            "打开ds的edge": {
                "name": "Edge",
                "title_contains": ["edge", "deepseek"],
                "title_uncontains": [],
                "path": "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
                "arguments": ["https://chat.deepseek.com"],
                "location": [],
                "size": [],
                "layout": "full",
                "monitor": 0,
                "maximized": true,
                "run_as_admin": false,
                "wait_time": 2000
            },

            "微软大战代码": {
                "name": "Visual Studio Code",
                "title_contains": ["visual studio code"],
                "title_uncontains": [],
                "path": "D:\\VSCODE\\Microsoft VS Code\\Code.exe",
                "arguments": [],  
                "location": [],
                "size": [],
                "layout": "full",
                "monitor": 1,
                "maximized" : true,
                "run_as_admin": false,
                "wait_time": 2500
            }
        },
```

注释如下：

**bb赖赖写这么多其实没必要全部细看，直接参考已有的config.json理解即可，效率更高**

1. template1: 模板名称，固定格式为templateX，X为从0开始的数字，中间不能加下划线。
   template0为“清空桌面”功能使用的模板，只保留一个占位用的none即可，参考已有的config.json

2. “微软大战代码”，“打开ds的edge”：**随意取名**，看得懂即可

3. "name"：输出日志时会使用的名称，**不影响使用**

4. "title_contains"： 读取窗口标题时，标题中含有的字符串，英文不分大小写
   
   1. 需要注意的是，title_contains可以包含多个字符串，且互为和关系，即**同时有这些字符串的标题才会被读取**
   
   2. 举例如["edge", "deepseek"]则会查询同时含有这两个字符串的窗口标题

5. "title_uncontains"： 读取窗口标题时，标题中**不含有**的字符串，英文不分大小写
   
   1. title_uncontains可以包含多个字符串，但互为与关系，即**含有任意一个字符串的标题都不被读取**
   
   2. 举例如"uncontains" : [“雷电”, "模拟器"]时，雷电模拟器和mumu模拟器均不会被读取

6. "path": 如图所示。需要注意的是**路径分隔符建议只使用双反斜杠\\\\**

7. "arguements"：参数，不同应用有不同用法，对于edge，arguments单填一个网址即可实现启动edge时同时打开一个网址

8. “location”和"size"：**早期测试时使用的参数**，后续可能会使用所以没删，**内容留空即可**

9. "layout"：关于位置的参数
   
   1. "layout": "full" 为全屏展示
   
   2. "layout": "left_half"为显示器左半边
   
   3. "layout": "right_half"为显示器右半边
   
   4. "layout": "upper_half"为显示器上半边
   
   5. "layout": "lower_half"为显示器下半边

10. "monitor": 显示器的位置。该项的值从0开始计算。
    
    1. 单显示器情况下，该项的值为0即可
    
    2. 多显示器情况下，从左边的显示器往右，该项的值由0开始递增：0, 1, 2...

11. "maximized": **早期测试时使用的参数**，后续不可能会再使用了但是我懒所以没删, **填true填false都行没区别**

12. "run_as_admin": true表示以管理员模式启动，false表示不以管理员模式启动

13. "wait_time"： 等待启动时间，**单位为毫秒**。当启动程序的时候，时间超过了该项设定的值，会报超时错误，需要根据程序启动时间调整

目前想不到其他需要写的内容了

只要记得在应用和应用、template和template之间要加逗号就行

---

# 功能介绍

打响指，切换到下一个工作区模板。没有下一个切换了就回到第一个。
工作区模板可以自行配置，修改config.json即可

在打完响指2s内，同心双棱形的抖动幅度逐渐上升的时候再打一个响指，最小化所有窗口（等价快捷键win+D）
