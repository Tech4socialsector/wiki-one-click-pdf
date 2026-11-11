app_name = "wiki_pdf"
app_title = "Wiki PDF"
app_publisher = "Mercy Selvanayagi"
app_description = "Custom App for Wiki PDF Download"
app_icon = "octicon octicon-file-directory"
app_color = "grey"
app_email = "mercy.selvanayagi@azimpremjifoundation.org"
app_license = "MIT"

# A bundle, so every build gets a new hashed URL and browsers never keep
# running a stale cached copy (plain /assets files are cached for 12 hours).
web_include_js = "wiki_pdf.bundle.js"
# Default look of wiki page content (font, alignment, heading and link colours),
# set in Wiki Style Settings and added to every page's <head>.
update_website_context = "wiki_pdf.wiki_pdf.doctype.wiki_style_settings.wiki_style_settings.update_website_context"

# Wiki 3 (Frappe 16) renders pages with its own layout, which loads neither
# web_include_js nor the website context above; this adds the Download PDF
# button script and the style settings to those pages instead.
after_request = ["wiki_pdf.web.add_assets_to_wiki_pages"]

# Wiki 3 shows some older page markdown (file links with spaces, images inside
# <center>) as raw text; this fixes it as pages are rendered.
#
# Frappe caches each website page once per language and serves that copy to
# everyone, but wiki pages differ for logged-in users (the "..." Edit Page
# menu), so logged-in users skip the cache.
before_request = [
    "wiki_pdf.markdown_fix.patch_wiki_renderer",
    "wiki_pdf.web.skip_page_cache_for_logged_in_users",
]
before_job = ["wiki_pdf.markdown_fix.patch_wiki_renderer"]

# Edits only mark the translated PDFs as outdated; they don't start a build
# (that happens on download, the Friday job, or an admin trigger).
doc_events = {
    "Wiki Page": {
        "on_update": "wiki_pdf.tasks.on_wiki_content_change",
        "on_trash": "wiki_pdf.tasks.on_wiki_content_change",
    },
    "Wiki Space": {
        "on_update": "wiki_pdf.tasks.on_wiki_content_change",
    },
    # Wiki 3: pages are "Wiki Document"s. Approved edits often update their
    # content with a direct db write (no on_update), then save the change
    # request, so that save is watched too.
    "Wiki Document": {
        "on_update": "wiki_pdf.tasks.on_wiki_content_change",
        "on_trash": "wiki_pdf.tasks.on_wiki_content_change",
    },
    "Wiki Change Request": {
        "on_update": "wiki_pdf.tasks.on_wiki_content_change",
    },
}

scheduler_events = {
    # Friday 6am (site timezone) so content edits made Mon-Thu are picked up,
    # and the run finishes well before anyone is back editing next week.
    "cron": {
        "0 6 * * 5": [
            "wiki_pdf.tasks.generate_weekly_translated_pdfs"
        ]
    }
}

