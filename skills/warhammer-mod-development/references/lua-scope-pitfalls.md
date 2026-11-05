# Lua 声明顺序、遮蔽与闭包

函数/回调重排后首次触发 nil、同名状态更新无效或闭包读到旧值时读取。语法通过只能说明文件可解析，不能证明实际回调绑定正确。

## 后声明的 local 不会补绑定

Lua 的局部名字从声明处开始生效。以下 `start` 中的 `finish` 绑定到外层或全局名字；后面的局部定义不会改变它，即使调用 `start` 时后者已经执行过：

```lua
local function start()
    finish() -- 这里尚未声明局部 finish
end
local function finish()
    return true
end
```

能调整顺序时先定义被调函数；互相引用时使用同一个前置声明：

```lua
local finish
local function start()
    return finish()
end
finish = function()
    return true
end
assert(start() == true)
```

前置声明后用赋值补定义。再次写 `local function finish` 会创建新的局部变量，使之前的闭包仍引用旧变量。赋值还必须在可能调用它的同步初始化或回调之前完成。

## 同名局部变量与状态所有权

内层 `local state` 会遮蔽外层状态；重构时核对每个读写绑定到哪一次声明。闭包捕获变量而非创建时的副本，后续重新赋值会被同一绑定的闭包看到；确需固定某次请求的值时，在相应调用作用域内保存快照。

`pcall` 不能修正错误绑定；临时用全局同名函数兜底会隐藏加载顺序和跨 MOD 冲突。先修声明或明确传入依赖，再判断业务分支。

## 验证实际调用路径

先做 Lua 5.1 兼容语法检查，再加载实际文件，驱动对应首 tick、监听或延迟回调。验证首次调用、重复初始化、状态更新与保存恢复中本次相关的路径，断言真实返回值/状态，而非只检查“没有抛错”。方法见 [离线回归](lua-offline-testing.md)；CA 字符串接口另按 [运行时契约](ca-string-api.md) 校准。
