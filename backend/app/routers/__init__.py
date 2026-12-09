"""业务路由汇总：所有模块共用一套资源路由，由领域服务完成分派。

archive_link 的固定路径 /api/archive-links 必须先于 resource 的
动态路径 /api/{module} 注册，否则会被当作未知业务模块拦截。
"""
from app.routers import archive_link, resource

ROUTERS = [archive_link, resource]
