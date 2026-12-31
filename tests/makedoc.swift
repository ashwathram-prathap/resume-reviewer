// Test helper: JSON spec on stdin, document bytes on stdout. Writes no files.
// Spec: {"format":"pdf|png|jpeg|heic","dark":bool,"pages":[[{"t":text,"s":size,"b":bold,"m":mono,"c":grey 0-1}]]}
import AppKit
let spec = try! JSONSerialization.jsonObject(with: FileHandle.standardInput.readDataToEndOfFile()) as! [String: Any]
let format = spec["format"] as! String, dark = spec["dark"] as? Bool ?? false
let pages = spec["pages"] as! [[[String: Any]]]
let W: CGFloat = 612, H: CGFloat = 792
func draw(_ c: CGContext, _ lines: [[String: Any]]) {
    c.setFillColor(CGColor(gray: dark ? 0.12 : 1, alpha: 1)); c.fill(CGRect(x: 0, y: 0, width: W, height: H))
    NSGraphicsContext.current = NSGraphicsContext(cgContext: c, flipped: false)
    var y = H - 40
    for l in lines {
        let s = CGFloat(l["s"] as? Double ?? 10.5), b = l["b"] as? Bool ?? false
        let g = CGFloat(l["c"] as? Double ?? (dark ? 0.9 : 0.05))
        let f = (l["m"] as? Bool ?? false) ? NSFont.monospacedSystemFont(ofSize: s, weight: .regular)
              : (b ? NSFont.boldSystemFont(ofSize: s) : NSFont.systemFont(ofSize: s))
        let a = NSAttributedString(string: l["t"] as! String, attributes: [.font: f, .foregroundColor: NSColor(white: g, alpha: 1)])
        let r = a.boundingRect(with: CGSize(width: W - 90, height: 2000), options: [.usesLineFragmentOrigin])
        y -= ceil(r.height)
        a.draw(with: CGRect(x: 45, y: y, width: W - 90, height: ceil(r.height)), options: [.usesLineFragmentOrigin])
        y -= 4
    }
}
let out = NSMutableData()
if format == "pdf" {
    var box = CGRect(x: 0, y: 0, width: W, height: H)
    let c = CGContext(consumer: CGDataConsumer(data: out)!, mediaBox: &box, nil)!
    for p in pages { c.beginPDFPage(nil); draw(c, p); c.endPDFPage() }
    c.closePDF()
} else {
    let k: CGFloat = 2
    let c = CGContext(data: nil, width: Int(W * k), height: Int(H * k), bitsPerComponent: 8, bytesPerRow: 0,
                      space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    c.scaleBy(x: k, y: k); draw(c, pages[0])
    let d = CGImageDestinationCreateWithData(out, "public.\(format)" as CFString, 1, nil)!
    CGImageDestinationAddImage(d, c.makeImage()!, nil); CGImageDestinationFinalize(d)
}
FileHandle.standardOutput.write(out as Data)
