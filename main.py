"""运行知光服务；一键启动脚本可在监听成功后打开浏览器。"""
import argparse
import os
from threading import Thread
import webbrowser

import uvicorn
from backend.app import app


def open_browser(url):
    try:
        if webbrowser.open(url, new=2):
            return
    except (OSError, webbrowser.Error):
        pass
    print(f"未能自动打开浏览器，请手动访问：{url}", flush=True)


class PreviewServer(uvicorn.Server):
    async def startup(self, sockets=None):
        # 只有本进程确实监听成功，才打开网页，避免误打开占用端口的服务。
        await super().startup(sockets=sockets)
        if not self.started or self.should_exit:
            return
        host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(self.config.host, self.config.host)
        if ":" in host:
            host = f"[{host}]"
        port = self.servers[0].sockets[0].getsockname()[1]
        url = f"http://{host}:{port}/"
        print(f"知光预览地址：{url}", flush=True)
        Thread(target=open_browser, args=(url,), daemon=True).start()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="启动知光 LuxLearn")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--open-browser", dest="browser", action="store_true", help="启动后打开默认浏览器")
    options.add_argument("--no-open", dest="browser", action="store_false", help="只启动服务，不打开浏览器")
    parser.set_defaults(browser=False)
    args = parser.parse_args()
    server_options = {"host": os.environ.get("HOST", "127.0.0.1"), "port": int(os.environ.get("PORT", 3000))}
    try:
        if args.browser:
            PreviewServer(uvicorn.Config(app, **server_options)).run()
        else:
            uvicorn.run(app, **server_options)
    except KeyboardInterrupt:
        # Uvicorn 完成关停后会重新抛出 Ctrl+C；不把正常退出打印成错误。
        pass
