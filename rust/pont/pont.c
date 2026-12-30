/* Pont vers MuPDF. Ses erreurs sautent d'une fonction C à l'autre (setjmp), ce que Rust ne sait pas attraper : tout ce
   qui peut échouer passe par ici et revient avec un code. Les fonctions sont cherchées dans mupdfcpp64.dll (le fichier
   même de l'appli habituelle) à la première facture. Un seul fil à la fois : le verrou est côté Rust. */
#include <windows.h>
#include <float.h>
#include <string.h>
#include "mupdf/fitz.h"
#include "mupdf/pdf.h"

#define FONCTIONS(X) X(fz_new_context_imp) X(fz_register_document_handlers) X(fz_var_imp) X(fz_push_try) X(fz_do_try) X(fz_do_always) X(fz_do_catch) \
  X(fz_caught_message) X(fz_open_memory) X(fz_open_document_with_stream) X(fz_drop_stream) X(fz_drop_document) X(fz_needs_password) X(fz_count_pages) \
  X(fz_load_page) X(fz_drop_page) X(fz_bound_page) X(fz_new_stext_page) X(fz_drop_stext_page) X(fz_new_stext_device) X(fz_run_page) X(fz_close_device) \
  X(fz_drop_device) X(fz_new_display_list_from_page) X(fz_drop_display_list) X(fz_bound_display_list) X(fz_run_display_list) X(fz_new_draw_device) \
  X(fz_new_draw_device_with_bbox) X(fz_new_pixmap_with_bbox) X(fz_clear_pixmap_with_value) X(fz_drop_pixmap) X(fz_device_gray) X(fz_device_rgb) \
  X(fz_rect_from_quad) X(fz_transform_quad) X(fz_union_rect) X(fz_intersect_rect) X(fz_transform_rect) \
  X(fz_round_rect) X(fz_font_ascender) X(fz_font_descender) X(fz_encode_character) X(fz_advance_glyph) X(fz_runetochar) X(pdf_specifics) \
  X(fz_set_warning_callback) X(fz_set_error_callback) X(pdf_create_document) X(pdf_new_graft_map) X(pdf_graft_mapped_page) X(pdf_drop_graft_map) \
  X(pdf_write_document) X(fz_new_output_with_buffer) X(fz_new_buffer) X(fz_drop_output) X(fz_close_output) X(fz_drop_buffer) X(fz_buffer_storage) X(pdf_drop_document) X(pdf_count_pages) \
  X(pdf_bake_document) X(pdf_load_page) X(pdf_page_transform) X(pdf_page_resources) X(pdf_page_contents) X(pdf_open_contents_stream) X(fz_read_all) X(pdf_graft_mapped_object) \
  X(pdf_new_xobject) X(pdf_drop_obj) X(pdf_dict_get) X(pdf_dict_put) X(pdf_dict_put_drop) X(pdf_dict_puts) X(pdf_new_dict) X(pdf_new_array) X(pdf_array_push) X(pdf_array_push_drop) X(pdf_array_len) \
  X(pdf_array_get) X(pdf_is_array) X(pdf_is_dict) X(pdf_add_stream) X(pdf_add_image) X(fz_new_image_from_buffer) X(fz_new_buffer_from_copied_data) X(fz_append_printf) X(fz_drop_image) X(fz_concat) \
  X(fz_invert_matrix) X(pdf_trailer) X(pdf_dict_put_text_string) X(fz_rethrow)
#define DECLARER(n) static __typeof__(n) *p_##n;
FONCTIONS(DECLARER)

#define fz_new_context_imp p_fz_new_context_imp
#define fz_var_imp p_fz_var_imp
#define fz_push_try p_fz_push_try
#define fz_do_try p_fz_do_try
#define fz_do_always p_fz_do_always
#define fz_do_catch p_fz_do_catch
/* 0 : retour direct, sans demander à Windows de dérouler la pile à travers la DLL */
#undef fz_setjmp
int __cdecl __attribute__((returns_twice)) _setjmp(jmp_buf, void *);
#define fz_setjmp(B) _setjmp(B, 0)

static const fz_matrix fz_identity_ici = {1, 0, 0, 1, 0, 0};
static fz_context *ctx;
static char erreur[512];
static void muet(void *u, const char *m) { (void)u; (void)m; }
static int echec(void) { const char *m = p_fz_caught_message(ctx); strncpy(erreur, m ? m : "?", sizeof erreur - 1); return -1; }
const char *pk_erreur(void) { return erreur; }

int pk_charger(HMODULE dll) {
  if (ctx) return 0;
#define CHERCHER(n) if (!(p_##n = (void *)GetProcAddress(dll, #n))) { strcpy(erreur, #n); return -1; }
  FONCTIONS(CHERCHER)
  ctx = fz_new_context_imp(NULL, NULL, 256 << 20, FZ_VERSION);
  if (!ctx) { strcpy(erreur, "contexte"); return -1; }
  p_fz_set_warning_callback(ctx, muet, NULL); p_fz_set_error_callback(ctx, muet, NULL);
  fz_try(ctx) p_fz_register_document_handlers(ctx);
  fz_catch(ctx) return echec();
  return 0;
}

/* `octets` doit rester en place tant que le document est ouvert. */
int pk_ouvrir(const unsigned char *octets, size_t n, const char *type, fz_document **sortie, int *pages, int *pdf, int *protege) {
  fz_stream *f = NULL; fz_document *d = NULL; fz_var(f); fz_var(d); *sortie = NULL;
  fz_try(ctx) {
    f = p_fz_open_memory(ctx, octets, n); d = p_fz_open_document_with_stream(ctx, type, f);
    *pdf = p_pdf_specifics(ctx, d) != NULL; *protege = p_fz_needs_password(ctx, d); *pages = *protege ? 0 : p_fz_count_pages(ctx, d);
  }
  fz_always(ctx) p_fz_drop_stream(ctx, f);
  fz_catch(ctx) { p_fz_drop_document(ctx, d); return echec(); }
  *sortie = d; return 0;
}
void pk_fermer(fz_document *d) { p_fz_drop_document(ctx, d); }

int pk_taille(fz_document *d, int numero, fz_rect *r) {
  fz_page *p = NULL; fz_var(p);
  fz_try(ctx) { p = p_fz_load_page(ctx, d, numero); *r = p_fz_bound_page(ctx, p); }
  fz_always(ctx) p_fz_drop_page(ctx, p);
  fz_catch(ctx) return echec();
  return 0;
}

/* ── Mots d'une page : exactement la méthode de PyMuPDF (extractWORDS) ── */
static fz_quad quad_lettre(fz_stext_line *line, fz_stext_char *ch) {
  if (line->wmode) return ch->quad;
  float asc = p_fz_font_ascender(ctx, ch->font), dsc = p_fz_font_descender(ctx, ch->font), fsize = ch->size, asc_dsc = asc - dsc + FLT_EPSILON;
  if (asc_dsc >= 1) return ch->quad;
  if (asc < 1e-3) { dsc = -0.1f; asc = 0.9f; asc_dsc = 1.0f; }
  if (asc_dsc < 1) { dsc = dsc / asc_dsc; asc = asc / asc_dsc; }
  asc_dsc = asc - dsc; asc = asc * fsize / asc_dsc; dsc = dsc * fsize / asc_dsc;
  float c = line->dir.x, s = line->dir.y;
  fz_matrix t1 = {c, -s, s, c, 0, 0}, t2 = {c, s, -s, c, 0, 0};
  if (c == -1) { t1.d = 1; t2.d = 1; }
  fz_matrix x1 = {1, 0, 0, 1, -ch->origin.x, -ch->origin.y}, x2 = {1, 0, 0, 1, ch->origin.x, ch->origin.y};
  fz_quad q = p_fz_transform_quad(p_fz_transform_quad(ch->quad, x1), t1);
  if (c == 1 && q.ul.y > 0) { q.ul.y = asc; q.ur.y = asc; q.ll.y = dsc; q.lr.y = dsc; }
  else { q.ul.y = -asc; q.ur.y = -asc; q.ll.y = -dsc; q.lr.y = -dsc; }
  if (q.ll.x < 0) { q.ll.x = 0; q.ul.x = 0; }
  if (q.lr.x - q.ll.x < FLT_EPSILON) {
    int g = p_fz_encode_character(ctx, ch->font, ch->c);
    if (g) { float w = p_fz_advance_glyph(ctx, ch->font, g, line->wmode); q.lr.x = q.ll.x + w * fsize; q.ur.x = q.lr.x; }
  }
  return p_fz_transform_quad(p_fz_transform_quad(q, t2), x2);
}
static fz_rect cadre(fz_stext_line *line, fz_stext_char *ch) {
  fz_rect r = p_fz_rect_from_quad(quad_lettre(line, ch));
  if (line->wmode && r.y1 < r.y0 + ch->size) r.y0 = r.y1 - ch->size;
  return r;
}
typedef void (*recevoir)(void *, const fz_rect *, const char *, size_t);

int pk_mots(fz_document *d, int numero, recevoir dire, void *u) {
  static const fz_rect vide = {(float)FZ_MAX_INF_RECT, (float)FZ_MAX_INF_RECT, (float)FZ_MIN_INF_RECT, (float)FZ_MIN_INF_RECT};
  fz_page *p = NULL; fz_stext_page *t = NULL; fz_device *dev = NULL; fz_var(p); fz_var(t); fz_var(dev);
  fz_try(ctx) {
    fz_stext_options o = {0}; o.flags = FZ_STEXT_PRESERVE_LIGATURES | FZ_STEXT_PRESERVE_WHITESPACE | FZ_STEXT_MEDIABOX_CLIP | FZ_STEXT_USE_CID_FOR_UNKNOWN_UNICODE;
    p = p_fz_load_page(ctx, d, numero); fz_rect page = p_fz_bound_page(ctx, p);
    t = p_fz_new_stext_page(ctx, page); dev = p_fz_new_stext_device(ctx, t, &o);
    p_fz_run_page(ctx, p, dev, fz_identity_ici, NULL); p_fz_close_device(ctx, dev);
    char mot[4096]; size_t n = 0; int lettres = 0, avant_rtl = 0; fz_rect w = vide;
#define FINIR() do { dire(u, &w, mot, n); w = vide; } while (0)
    for (fz_stext_block *b = t->first_block; b; b = b->next) {
      if (b->type != FZ_STEXT_BLOCK_TEXT) continue;
      for (fz_stext_line *l = b->u.t.first_line; l; l = l->next) {
        n = 0; lettres = 0;
        for (fz_stext_char *c = l->first_char; c; c = c->next) {
          fz_rect r = cadre(l, c);
          if (!fz_is_infinite_rect(page) && (page.x0 >= r.x1 || page.y0 >= r.y1 || page.x1 <= r.x0 || page.y1 <= r.y0)) continue;
          if (!lettres && c->c == 0x200d) continue;
          int coupe = c->c <= 32 || c->c == 160 || (c->c >= 0x202a && c->c <= 0x202e), rtl = c->c >= 0x590 && c->c <= 0x900;
          if (coupe || rtl != avant_rtl) {
            if (!lettres && coupe) continue;
            if (!fz_is_empty_rect(w)) FINIR();
            n = 0; lettres = 0;
            if (coupe) continue;
          }
          if (n + 8 < sizeof mot) n += p_fz_runetochar(mot + n, c->c);
          avant_rtl = rtl; lettres++; w = p_fz_union_rect(w, r);
        }
        if (lettres && !fz_is_empty_rect(w)) FINIR();
        lettres = 0;
      }
    }
  }
  fz_always(ctx) { p_fz_drop_device(ctx, dev); p_fz_drop_stext_page(ctx, t); p_fz_drop_page(ctx, p); }
  fz_catch(ctx) return echec();
  return 0;
}

/* ── Image d'une page, ou d'une partie (`zone`), en gris (n = 1) ou en couleurs (n = 3) ── */
typedef void (*recevoir_image)(void *, const unsigned char *, int w, int h, int pas);
int pk_image(fz_document *d, int numero, const fz_matrix *m, const fz_rect *zone, int n, recevoir_image dire, void *u) {
  fz_page *p = NULL; fz_display_list *l = NULL; fz_pixmap *x = NULL; fz_device *dev = NULL; fz_var(p); fz_var(l); fz_var(x); fz_var(dev);
  static const fz_rect tout = {(float)FZ_MIN_INF_RECT, (float)FZ_MIN_INF_RECT, (float)FZ_MAX_INF_RECT, (float)FZ_MAX_INF_RECT};
  fz_try(ctx) {
    p = p_fz_load_page(ctx, d, numero); l = p_fz_new_display_list_from_page(ctx, p);
    fz_rect r = p_fz_bound_display_list(ctx, l); if (zone) r = p_fz_intersect_rect(r, *zone);
    fz_irect b = p_fz_round_rect(p_fz_transform_rect(r, *m));
    x = p_fz_new_pixmap_with_bbox(ctx, n == 1 ? p_fz_device_gray(ctx) : p_fz_device_rgb(ctx), b, NULL, 0);
    p_fz_clear_pixmap_with_value(ctx, x, 0xFF);
    dev = zone ? p_fz_new_draw_device_with_bbox(ctx, *m, x, &b) : p_fz_new_draw_device(ctx, *m, x);
    p_fz_run_display_list(ctx, l, dev, fz_identity_ici, zone ? *zone : tout, NULL); p_fz_close_device(ctx, dev);
    dire(u, x->samples, x->w, x->h, (int)x->stride);
  }
  fz_always(ctx) { p_fz_drop_device(ctx, dev); p_fz_drop_pixmap(ctx, x); p_fz_drop_display_list(ctx, l); p_fz_drop_page(ctx, p); }
  fz_catch(ctx) return echec();
  return 0;
}

/* ── Dossiers PDF : pages d'une facture recopiées telles quelles (texte et dessins compris) sur les pages du dossier ── */
int pk_cuire(fz_document *d) {                              /* tampons et champs remplis : dessinés dans la page */
  fz_try(ctx) p_pdf_bake_document(ctx, p_pdf_specifics(ctx, d), 1, 1);
  fz_catch(ctx) return echec();
  return 0;
}
/* Ajoute `objet` (dessiné dans son propre repère, puis placé par `m`) par-dessus la page. */
static void poser(pdf_document *doc, pdf_page *page, pdf_obj *objet, fz_matrix m, int numero) {
  pdf_obj *o = page->obj, *res = NULL, *x = NULL, *vieux, *liste = NULL, *s = NULL; fz_buffer *b = NULL; char nom[24]; snprintf(nom, sizeof nom, "PK%d", numero);
  fz_var(res); fz_var(x); fz_var(liste); fz_var(s); fz_var(b);
  fz_try(ctx) {
    res = p_pdf_page_resources(ctx, page);
    if (!p_pdf_is_dict(ctx, res)) { res = p_pdf_new_dict(ctx, doc, 1); p_pdf_dict_put_drop(ctx, o, PDF_NAME(Resources), res); }
    x = p_pdf_dict_get(ctx, res, PDF_NAME(XObject));
    if (!p_pdf_is_dict(ctx, x)) { x = p_pdf_new_dict(ctx, doc, 1); p_pdf_dict_put_drop(ctx, res, PDF_NAME(XObject), x); }
    p_pdf_dict_puts(ctx, x, nom, objet);
    liste = p_pdf_new_array(ctx, doc, 3);
    b = p_fz_new_buffer_from_copied_data(ctx, (const unsigned char *)"q\n", 2); s = p_pdf_add_stream(ctx, doc, b, NULL, 0); p_pdf_array_push(ctx, liste, s); p_pdf_drop_obj(ctx, s); s = NULL; p_fz_drop_buffer(ctx, b); b = NULL;
    vieux = p_pdf_dict_get(ctx, o, PDF_NAME(Contents));
    if (p_pdf_is_array(ctx, vieux)) for (int i = 0; i < p_pdf_array_len(ctx, vieux); i++) p_pdf_array_push(ctx, liste, p_pdf_array_get(ctx, vieux, i)); else if (vieux) p_pdf_array_push(ctx, liste, vieux);
    b = p_fz_new_buffer(ctx, 128); p_fz_append_printf(ctx, b, "\nQ\nq\n%g %g %g %g %g %g cm\n/%s Do\nQ\n", m.a, m.b, m.c, m.d, m.e, m.f, nom);
    s = p_pdf_add_stream(ctx, doc, b, NULL, 0); p_pdf_array_push(ctx, liste, s);
    p_pdf_dict_put(ctx, o, PDF_NAME(Contents), liste);
  }
  fz_always(ctx) { p_pdf_drop_obj(ctx, s); p_pdf_drop_obj(ctx, liste); p_fz_drop_buffer(ctx, b); }
  fz_catch(ctx) p_fz_rethrow(ctx);
}
/* `zone` : dans le repère de la page affichée (haut à gauche, vers le bas). */
int pk_poser_page(fz_document *cible, int page, fz_document *source, int n, const fz_rect *zone, int numero) {
  pdf_document *doc = p_pdf_specifics(ctx, cible), *src = p_pdf_specifics(ctx, source); pdf_page *a = NULL, *de = NULL; pdf_obj *res = NULL, *x = NULL; fz_stream *f = NULL; fz_buffer *b = NULL; pdf_graft_map *g = NULL;
  fz_var(a); fz_var(de); fz_var(res); fz_var(x); fz_var(f); fz_var(b); fz_var(g);
  fz_try(ctx) {
    a = p_pdf_load_page(ctx, doc, page); de = p_pdf_load_page(ctx, src, n);
    fz_rect ra, rs; fz_matrix ma, ms, inv; p_pdf_page_transform(ctx, a, &ra, &ma); p_pdf_page_transform(ctx, de, &rs, &ms);
    f = p_pdf_open_contents_stream(ctx, src, p_pdf_page_contents(ctx, de)); b = p_fz_read_all(ctx, f, 1 << 16);
    g = p_pdf_new_graft_map(ctx, doc); res = p_pdf_graft_mapped_object(ctx, g, p_pdf_page_resources(ctx, de));
    fz_rect vue = p_fz_transform_rect(rs, ms); static const fz_matrix un = {1, 0, 0, 1, 0, 0};
    x = p_pdf_new_xobject(ctx, doc, rs, un, res, b);
    fz_matrix va = {(zone->x1 - zone->x0) / (vue.x1 - vue.x0), 0, 0, (zone->y1 - zone->y0) / (vue.y1 - vue.y0), 0, 0}; va.e = zone->x0 - vue.x0 * va.a; va.f = zone->y0 - vue.y0 * va.d;
    inv = p_fz_invert_matrix(ma);
    poser(doc, a, x, p_fz_concat(p_fz_concat(ms, va), inv), numero);
  }
  fz_always(ctx) { p_pdf_drop_obj(ctx, x); p_pdf_drop_obj(ctx, res); p_pdf_drop_graft_map(ctx, g); p_fz_drop_buffer(ctx, b); p_fz_drop_stream(ctx, f); p_fz_drop_page(ctx, (fz_page *)de); p_fz_drop_page(ctx, (fz_page *)a); }
  fz_catch(ctx) return echec();
  return 0;
}
int pk_poser_image(fz_document *cible, int page, const unsigned char *o, size_t n, const fz_rect *zone, int numero) {
  pdf_document *doc = p_pdf_specifics(ctx, cible); pdf_page *a = NULL; pdf_obj *x = NULL; fz_buffer *b = NULL; fz_image *im = NULL; fz_var(a); fz_var(x); fz_var(b); fz_var(im);
  fz_try(ctx) {
    a = p_pdf_load_page(ctx, doc, page); fz_rect ra; fz_matrix ma; p_pdf_page_transform(ctx, a, &ra, &ma);
    b = p_fz_new_buffer_from_copied_data(ctx, o, n); im = p_fz_new_image_from_buffer(ctx, b); x = p_pdf_add_image(ctx, doc, im);
    fz_matrix va = {zone->x1 - zone->x0, 0, 0, -(zone->y1 - zone->y0), zone->x0, zone->y1};      /* une image occupe le carré 0-1, vers le haut */
    poser(doc, a, x, p_fz_concat(va, p_fz_invert_matrix(ma)), numero);
  }
  fz_always(ctx) { p_pdf_drop_obj(ctx, x); p_fz_drop_image(ctx, im); p_fz_drop_buffer(ctx, b); p_fz_drop_page(ctx, (fz_page *)a); }
  fz_catch(ctx) return echec();
  return 0;
}
typedef void (*recevoir_octets)(void *, const unsigned char *, size_t);
/* `secret` vide : sans mot de passe ; sinon AES 256. */
int pk_ecrire(fz_document *d, const char *secret, const char *createur, recevoir_octets dire, void *u) {
  pdf_document *doc = p_pdf_specifics(ctx, d); fz_buffer *b = NULL; fz_output *s = NULL; fz_var(b); fz_var(s);
  fz_try(ctx) {
    pdf_obj *info = p_pdf_dict_get(ctx, p_pdf_trailer(ctx, doc), PDF_NAME(Info)); if (p_pdf_is_dict(ctx, info)) p_pdf_dict_put_text_string(ctx, info, PDF_NAME(Creator), createur);
    pdf_write_options o; memset(&o, 0, sizeof o); o.do_compress = 1; o.do_compress_images = 1; o.do_compress_fonts = 1; o.do_garbage = 3; o.permissions = ~0; o.do_encrypt = PDF_ENCRYPT_NONE;
    if (*secret) { o.do_encrypt = PDF_ENCRYPT_AES_256; strncpy(o.upwd_utf8, secret, sizeof o.upwd_utf8 - 1); strncpy(o.opwd_utf8, secret, sizeof o.opwd_utf8 - 1); }
    b = p_fz_new_buffer(ctx, 1 << 20); s = p_fz_new_output_with_buffer(ctx, b); p_pdf_write_document(ctx, doc, s, &o); p_fz_close_output(ctx, s);
    unsigned char *p; size_t n = p_fz_buffer_storage(ctx, b, &p); dire(u, p, n);
  }
  fz_always(ctx) { p_fz_drop_output(ctx, s); p_fz_drop_buffer(ctx, b); }
  fz_catch(ctx) return echec();
  return 0;
}
