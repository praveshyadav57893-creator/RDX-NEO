@app.route("/")
def home():
    tpl_path = os.path.join(BASE_DIR, "templates", "index.html")
    if os.path.exists(tpl_path):
        return render_template("index.html")

    for fallback in ("web/index.html", "index.html"):
        fb_path = os.path.join(BASE_DIR, fallback)
        if os.path.exists(fb_path):
            with open(fb_path, "r", encoding="utf-8") as f:
                return f.read(), 200

    return "RDX-NEO is running", 200
