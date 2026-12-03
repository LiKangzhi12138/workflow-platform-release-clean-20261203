# CentOS 7 公网 HTTPS 部署安全边界审查

审查日期：2026-10-19。范围：本地 `D:\workspace\workflow-platform` 源码与部署文件的静态、只读审查；**没有连接服务器、读取生产密钥、运行 Docker 或验证公网访问**。服务器六容器 Healthy、CPU 联邦验证通过、端口占用及 SELinux 状态均为用户提供的现场信息，仍须部署前复核。本报告只新增此文档。

## 结论与发布门槛

**当前版本不应直接开放公网。** `POST /api/auth/register` 无需登录，且请求者可指定 `SERVER`；登录实现还将会话 ID 写入响应和 Java 日志，前端调试日志会输出包含密码的登录/注册请求。公网反向代理可以关闭整个公开注册入口，但不能给注册流程提供可靠的“只准 CLIENT”授权，也不能消除已写入应用响应与日志的敏感值。若要保留公网 CLIENT 自助注册，**必须修改认证业务代码**，在服务端固定/受控授予角色；无代码改动的临时方案只能是完全关闭公网注册并使用现有账号，还要处理会话泄漏和 Cookie/CSRF 问题，不能作为最终公开上线验收。

| 级别 | 已由源码确认的事实 | 公网前最低处理 |
|---|---|---|
| 阻塞 | 任意未登录请求可提交 `roleCode=SERVER` 注册。`SecurityConfig.java` 放行注册；`RegisterRequest.java` 接受两种角色；`AuthServiceImpl.java` 原样持久化。 | 服务端禁止公开创建 SERVER；若暂不改代码，公网代理拒绝**所有**注册请求，且验证无绕过。 |
| 阻塞 | `AuthServiceImpl.java` 登录响应包含 `sessionId`，并在日志中记录同一 ID；`frontend-web/src/views/LoginView.vue`、`RegisterView.vue` 记录包含密码的 `payload`，`frontend-web/src/api/http.ts` 记录响应正文。 | 删除应用响应与日志中的会话 ID、前端密码和完整认证响应调试输出；核查已有日志访问与保留。它们并非已证明可被匿名远程读取，但显著扩大泄漏面。 |
| 高 | `SecurityConfig.java` 显式禁用 CSRF；Cookie 认证用于状态变更接口。`application.yml` 和生产 Compose 的 `SESSION_COOKIE_SECURE` 默认 `false`，真实服务器环境值未读取。 | 在 HTTPS 域下确认 Cookie 为 `Secure; HttpOnly; SameSite`；给 Cookie 会话写操作补 CSRF/可信 Origin 防护并验证兼容上传。CORS 不能替代 CSRF。参见 [Spring Security CSRF 文档](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)。 |
| 高 | `/api/internal/**` 被 Spring Security 放行；两类回调执行签名校验。`/api/health/**` 也放行，其中 `/api/health/python` 会请求 Python。 | TLS 入口拒绝 `/api/internal/**`；健康接口只保留必要的公开探针或限制来源；检查回调签名及日志。内部签名并非公开暴露内部 API 的理由。 |
| 需现场验证 | Docker 20.10 的 `127.0.0.1:18081` 绑定不应被当作绝对隔离边界。Docker 官方指出 28.0.0 以前，同一二层网络的主机可能访问发布到 localhost 的端口。 | 从同一二层网络的另一台主机实测 18081 不可达，并核查主机防火墙/DOCKER-USER 与直达容器网络路由；若可达须先封闭。参见 [Docker 端口发布文档](https://docs.docker.com/engine/network/port-publishing/)。 |

“代码已确认”只表示本地当前文件如此；**未验证服务器正在运行的镜像与这些文件完全一致**。本地 `.env.cpu-prod` 不存在，只有 `.env.cpu-prod.template`；未读取服务器真实环境变量或密码。

## 认证、账号和角色接口清单

已枚举 `service-java/src/main/java/com/workflow/controller/` 的路由、`SecurityConfig.java`、`SysUserMapper` 写入调用，以及 `service-python/app/api/`：

| API/路径 | 认证状态及作用 | 代码依据 |
|---|---|---|
| `POST /api/auth/register` | **匿名可调用**；请求正文含 `roleCode`，允许 `CLIENT` 或 `SERVER`，创建 `sys_user` 且状态为 `ACTIVE`。 | `AuthController.java:23`、`SecurityConfig.java:98-99`、`RegisterRequest.java:26-28`、`AuthServiceImpl.java:47-94` |
| `POST /api/auth/login` | 匿名可调用；从 `sys_user` 验证密码，将角色写入 HttpSession，返回用户信息和会话 ID。 | `AuthController.java:29`、`SecurityConfig.java:98`、`WorkflowUserDetailsService.java:20-33`、`AuthServiceImpl.java:98-145` |
| `GET /api/dashboard/overview` | 需登录；通过 `LoginUserContext` 读取当前用户及角色并返回概览。**未发现独立 `/api/auth/me` 路由**。 | `DashboardController.java:21`、`DashboardServiceImpl.java:68-98` |
| `GET /api/system/runtime` | 需登录；读取当前用户，返回运行模式及受角色约束的导入能力。 | `SystemRuntimeController.java:21-39` |
| `GET /api/users/servers` | 需登录；列出可选 SERVER 账号；只读。 | `UserQueryController.java:20-56` |
| `POST /api/internal/python/jobs/callback`、`POST /api/internal/standalone/callback` | 匿名路由，但服务层验证回调签名；应仅供内部 Python 调用。 | `SecurityConfig.java:101`、两个 `*CallbackController.java`、`WorkflowServiceImpl.java:1082-1113`、`ValidationServiceImpl.java:721-752` |

当前扫描到的 Java HTTP 控制器中**没有单独的修改用户角色、管理员创建用户或修改密码 API**；账号写入只见 `AuthServiceImpl.register()`。Python API 只有 `/internal/*` 作业/模型/聚合接口与健康路由，没有注册/登录或修改 Java 用户角色的路由；生产 Compose 未发布 Python 端口。上述是现有代码范围内的结论，不排除服务器镜像与本地源码不一致。

实际提权链：匿名 `POST /api/auth/register`，提交合法新用户名/邮箱和 `roleCode=SERVER` → `RegisterRequest` 校验通过 → `AuthServiceImpl.register` 将角色写入 `sys_user` → 用该账号 `POST /api/auth/login` → `WorkflowUserPrincipal.from` 从数据库映射 `SERVER` 权限 → `SessionAuthenticationFilter` 以后续会话的角色建立 Spring 权限 → `@PreAuthorize("hasAuthority('SERVER')")` 的接口可访问。前端注册页也提供 SERVER 选项（`frontend-web/src/views/RegisterView.vue`），但**服务器端的角色信任才是根因**。

## 代理层能否关闭注册

可以在独立 TLS 入口拒绝整个 `/api/auth/register` 路由及所有方法，并且最好默认拒绝 `/api/auth/`，仅显式放行 `/api/auth/login`；同时拒绝 `/api/internal/`。这样可供已有账号进行**封闭注册模式**的临时验证。前端 `/register` 页面仍在，但提交会被拒绝；不能宣称 CLIENT 可自助注册。

代理规则并非服务端授权：现有 Gateway、Java 容器或 Docker 网络一旦可被绕开 TLS 入口，仍能访问匿名注册。Nginx `location` 使用规范化 URI 匹配，但 `proxy_pass` 不带 URI 时可能把原始 URI 送上游；编码、双斜线、点段、大小写、末尾斜线和不同 HTTP 方法都应逐项实测，不能只靠一个 `location = /api/auth/register` 宣称彻底阻断。[Nginx location 匹配](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)、[proxy_pass URI 规则](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)。最终修复应在 Java 注册服务中控制角色授予；公网注册策略须先由项目负责人确定。

## 当前 Gateway 与 HTTP 转发

`nginx.conf` 以 `location /` 提供 Vue 静态资源并将未知页面路径回退到 `/index.html`；`location /api/` 反代 Java，`proxy_pass ${JAVA_UPSTREAM_URL}` 不附 URI，保留 `/api` 前缀。前端构建默认 `VITE_API_BASE_URL=/api`（`frontend-web/Dockerfile`、`frontend-web/src/api/http.ts`），因此单域名同源 HTTPS 最省改动。

上传限制当前是 Gateway `client_max_body_size=1024m`、Java 单文件 `1024MB`/请求 `1050MB`。新增 TLS 入口必须设置不低于**实际允许请求**的上限，并校核两个内层限制；如果上传接近上限，先确定产品上限，避免外层 413 或内层拒绝。Gateway 的 `/api/` 已有 `proxy_request_buffering off`、`proxy_buffering off`、`proxy_read_timeout 600s`、`proxy_send_timeout 600s`、`proxy_connect_timeout 60s`。外层至少保持 HTTP/1.1、上传流式转发、不提前缓冲大请求，并按实际 API 最长同步等待时间设置不短于内层的读/发送超时。前端 Axios 默认超时也是 600000 ms；Python Runtime 读超时可达 1800/7200 秒，但那是**Java/Python 内部调用**，不能直接假设每个浏览器请求需等待 7200 秒。未发现 WebSocket 路由；若以后新增，需另配 Upgrade 头。[Nginx 缓冲与超时语义](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)。

**双层代理头问题已由配置确认**：Gateway 的 `X-Forwarded-Proto` 被设为 `$scheme`，外层 HTTPS 到 Gateway 的这一跳是 HTTP，故 Java 可能只看到 `http`；`X-Forwarded-Port` 也会被覆盖为内部 80。Java 启用 `server.forward-headers-strategy: framework`。不能只在外层设置 `X-Forwarded-Proto=https` 就假定它到达 Java。

## 推荐的最小 HTTPS 架构

在**独立 Compose 项目**中部署一个 TLS 反向代理；只该代理发布宿主机 TCP 443，TCP 80 仅用于 HTTP→HTTPS 跳转或证书 HTTP-01 验证。绝不使用已占用的 81；现有 Gateway 继续绑定 `127.0.0.1:18081`，Java/Python/Runtime/MySQL 不新增宿主机端口。域名、DNS、证书来源和真实端口现场确认后再写配置。代理镜像与证书文件单独放 `/home/workflow-platform-prod/` 下受控目录，私钥只读挂载且限制权限；不要把证书或 `.env.cpu-prod` 烘入镜像。

为保持现有六容器不变，代理项目可把生产 Compose 的**现有默认网络**声明为 `external`（预期 `workflow-platform-cpu-prod_default`，须以 `docker network ls/inspect` 现场确认），通过服务名访问 `gateway:80` 与 `service-java:8080`：

```text
浏览器 HTTPS:443 → 独立 TLS 代理
  /            → gateway:80       （Vue 静态资源和 SPA 路由）
  /api/...     → service-java:8080（保留原始 /api 路径，直接写入可信 HTTPS 转发头）
  /api/internal/... → TLS 代理拒绝
  /api/auth/register → 上线前按“关闭注册/安全自助注册”策略处理
```

`/api` 直达 Java 可避开现有 Gateway 对 `X-Forwarded-Proto/Port` 的覆盖；外层代理必须覆盖客户端输入的 `Host`、`X-Forwarded-Host`、`X-Forwarded-Proto=https`、`X-Forwarded-Port=443`、`X-Real-IP`，并只按可信代理链处理 `X-Forwarded-For`，拒绝未知 Host。TLS 入口同时应限制登录请求速率、关闭私有 API 的缓存，并明确安全响应头；其具体阈值以真实流量调优。**不要**把客户端自带 `Forwarded` 或 `X-Forwarded-*` 原样信任。单域名 `/api` 同源时，Java `APP_ALLOWED_ORIGINS` 可保持空；若确有跨域前端，只允许准确的 `https://域名`，不用通配模式，且需校验凭证跨域行为。Cookie 以实际登录响应的属性验收，推荐服务端 `SESSION_COOKIE_SECURE=true`；如暂不重启 Java，Nginx 可对确切会话 Cookie 使用 `proxy_cookie_flags ... secure httponly samesite=lax`，但须验收实际 `Set-Cookie`，且不能替代应用侧修复。[Nginx Cookie flags](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_flags)。

独立 Compose **不会自动形成独立安全网络**：若代理加入生产默认网络，它也能连到 Java、Python、MySQL 和 Runtime，代理容器失陷时横向可达范围较大。它只隔离 Compose 生命周期，不能隔离网络访问。若需要收紧到“只见 Gateway/Java”，后续应给它们增设专用 edge 网络并重建相关容器；这不符合本轮保持六容器不变的优先方案。不能把代理直接改为只访问 `gateway:80`，因为上面的 HTTPS 转发头会被覆盖，除非先调整 Gateway 配置。[Docker Compose 跨项目网络与服务发现](https://docs.docker.com/compose/how-tos/networking/)。

SELinux Enforcing 下，若改用**宿主机 Nginx**访问 `127.0.0.1:18081`，需现场检查 `httpd_can_network_connect` 与端口/证书文件标签；更改该布尔值是宿主机范围的策略变化，先评估其他项目。独立 Docker 代理可减少宿主机 Nginx 相关配置，但证书挂载与 SELinux 标签仍需验证，不应一律执行 `:z` 或宽授权。参见 [RHEL 7 SELinux 指南](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/7/pdf/selinux_users_and_administrators_guide/red_hat_enterprise_linux-7-selinux_users_and_administrators_guide-en-us.pdf)。

## 由用户后续手动执行的顺序与通过标准

以下为**部署步骤**，不是本轮已执行的操作；不要打印环境文件、Docker 环境变量或 Cookie 值。当前仍缺域名、证书、现场网络与公网注册策略，因此不能填写最终可执行的域名/证书路径。

1. **先决定注册策略并修复阻塞项。** 公网 CLIENT 自助注册：Java 仅允许创建 CLIENT，SERVER 账号走受控初始化/管理流程；同步删除会话 ID 返回/日志和前端密码日志，补 Cookie/CSRF 防护。若短期只使用现有账号：代理关闭所有公网注册方法，告知用户注册页不可用，并在服务器侧确认无其他入口。上线判据：匿名无法创建 SERVER；登录响应/日志/浏览器控制台无密码或会话 ID。
2. **现场只读复核。** 执行 `docker info --format '{{.ServerVersion}}'`、`docker-compose version`、`docker ps --format 'table {{.Names}}\t{{.Ports}}'`、`docker network ls --filter label=com.docker.compose.project=workflow-platform-cpu-prod`、`docker network inspect workflow-platform-cpu-prod_default`、`ss -ltn`、`getenforce`、`firewall-cmd --list-all`；核查 DNS 指向、80/443 无冲突、81 保持原项目、18081 仅预期绑定且从同二层网络不可直达。只检查环境**键是否配置**，不要回显值。生产镜像版本/哈希须与所审源码对应。
3. **准备独立代理配置。** 新 Compose 使用不同项目名，`external` 引用现场已确认的生产网络；只该代理映射 80/443；将域名证书/私钥以只读受控挂载；配置未知 Host 拒绝、80 跳转、443 TLS、上述路径路由与阻断、请求大小/超时/可信头。通过 `docker-compose -f <代理文件> config` 和代理 `nginx -t` 后再启动**代理项目本身**；不要对六服务原项目执行 `up`/`down`。证书签发方式需先选定，若用 HTTP-01，确保 80 可达；若用 DNS-01，可只开放 443 给用户访问。
4. **开放网络入口。** 在服务器防火墙/云安全组仅开放 TCP 443（HTTP-01 或跳转时再开放 TCP 80）；不开放 81、18081、8080、8000、8010、8020、3306。检查 IPv4、IPv6、NAT/端口映射和其他 Docker 项目的暴露情况，不修改其规则。
5. **外网验收。** 从外部网络检查可信证书、TLS 域名匹配、HTTP→HTTPS、未知 Host 被拒、`/` 和前端深链可达；登录后确认 Cookie `Secure; HttpOnly; SameSite`、`/api/dashboard/overview` 正常；未登录访问受保护接口为 401；被禁用的注册与 `/api/internal/` 在公网为 403/404 且未写入业务数据；测试路径变体和伪造转发头无绕过；检查大文件上传、结果图片、长任务与回调正常，YOLO/InternImage 验证仍成功。观察代理、Gateway、Java/Python 日志，但不记录或传播敏感值。
6. **回滚。** 若代理、TLS 或路由异常，只停止独立代理项目并撤回新增的 80/443 暴露；现有六服务、18081 绑定与业务数据保持原样。任何 Java/Gateway 镜像修复应另有版本化回退方案和已核验备份，不能用 `docker-compose down -v`。

## 未经现场验证的事项

服务器正在运行的镜像是否包含本地看到的认证实现；真实 `.env.cpu-prod` 的 Cookie/CORS 值；实际生产网络名和成员；Docker 20.10 下 18081 同二层访问情况；防火墙与云安全组；域名、证书和 ACME 路径；已有账号及日志保留权限；真实跨网大上传和长任务行为。上述任何一项不能由本次静态审查宣称通过。
