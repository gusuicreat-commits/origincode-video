// 用法：出图 <输出目录> <帧号,帧号… 或 起-止>。后台渲染画面.html，每帧一张 1080×1920。
import AppKit; import WebKit
let a = CommandLine.arguments, out = URL(fileURLWithPath: a[1])
var list = [Int](); if a[2].contains("-") { let p = a[2].split(separator: "-").map { Int($0)! }; list = Array(p[0]...p[1]) } else { list = a[2].split(separator: ",").map { Int($0)! } }
NSApplication.shared.setActivationPolicy(.prohibited)
@MainActor func go() async {
  let r = NSRect(x: 0, y: 0, width: 1080, height: 1920), cfg = WKWebViewConfiguration()
  cfg.userContentController.addUserScript(WKUserScript(source: "window.requestAnimationFrame=f=>setTimeout(()=>f(performance.now()),0)", injectionTime: .atDocumentStart, forMainFrameOnly: true))
  cfg.userContentController.addUserScript(WKUserScript(source: "window.E=[];addEventListener('error',e=>E.push(e.message));addEventListener('unhandledrejection',e=>E.push(String(e.reason)+(e.reason&&e.reason.stack||'')));const ce=console.error;console.error=(...a)=>{E.push(a.join(' ').slice(0,900));ce(...a)}", injectionTime: .atDocumentStart, forMainFrameOnly: true))
  let w = WKWebView(frame: r, configuration: cfg), win = NSWindow(contentRect: r, styleMask: .borderless, backing: .buffered, defer: false); win.contentView = w
  w.load(URLRequest(url: URL(string: "http://127.0.0.1:\(a[3])/index.html"+(a.count>4 && a[4]=="classic" ? "?type=classic" : ""))!))
  for _ in 0..<350 { try? await Task.sleep(nanoseconds: 100_000_000); if let k = try? await w.evaluateJavaScript("window.ready||0") as? Int, k == 1 { break } }
  if let e = try? await w.evaluateJavaScript("JSON.stringify(window.E)") as? String, e != "[]" { print(e) }
  guard let ready = try? await w.evaluateJavaScript("window.ready||0") as? Int, ready == 1 else { print("舞台初始化失败"); exit(2) } 
  let sc = WKSnapshotConfiguration(); sc.rect = r; sc.afterScreenUpdates = true; sc.snapshotWidth = NSNumber(value: 1080 / Double(NSScreen.main?.backingScaleFactor ?? 1)); var bad = 0; let t0 = Date()
  for f in list {
    do { _ = try await w.callAsyncJavaScript("await at(t);return 1", arguments: ["t": Double(f) / 30], in: nil, contentWorld: .page)
      let im = try await w.takeSnapshot(configuration: sc); let cg = im.cgImage(forProposedRect: nil, context: nil, hints: nil)!
      if cg.width != 1080 || cg.height != 1920 { print("画面尺寸不符", cg.width, cg.height); exit(2) }
      try NSBitmapImageRep(cgImage: cg).representation(using: .jpeg, properties: [.compressionFactor: 0.95])!.write(to: out.appendingPathComponent(String(format: "%05d.jpg", f)))
    } catch { bad += 1; print(f, ((error as NSError).userInfo["WKJavaScriptExceptionMessage"] ?? error.localizedDescription)) } }
  if bad > 0 {exit(3)}
  if out.lastPathComponent == "sample" {
    do {
      guard let info = try await w.callAsyncJavaScript("return JSON.stringify(await window.inspectFilm())", arguments: [:], in: nil, contentWorld: .page) as? String else { exit(4) }
      try info.write(to: out.appendingPathComponent("sight.json"), atomically:true, encoding:.utf8)
    } catch {print("检查三维取景失败",error);exit(4)}
  }
  print(list.count, "张 缺", bad, String(format: "%.0f秒", Date().timeIntervalSince(t0))); exit(0)
}
Task { await go() }; NSApplication.shared.run()

