"""Apply the native-menu MinhCanon alpha to M-Film v0.3.0. No device access."""
from pathlib import Path
import sys

root = Path(sys.argv[1])
p = root / 'ml-dev/fork/src/filmos_mod.h'
s = p.read_text()
if 'MinhCanon native menu' in s:
    raise SystemExit('Already patched; use a fresh source tree.')
if (root / 'VERSION').read_text().strip() != '0.3.0':
    raise SystemExit('Wrong M-Film source version')
# Only the module startup and three display/key hooks are replaced. All Canon
# buttons and Canon screens remain under the original firmware / native ML.
start = s.index('static unsigned int filmos_init()')
end = s.index('MODULE_INFO_START()', start)
replacement = r'''
/* MinhCanon native menu: experimental, no new AF algorithm. */
static int minh_recipe = 0;

struct minh_color_recipe { int ps, contrast, saturation, tone, sharp; };
static const struct minh_color_recipe minh_colors[] = {
    { PS_STANDARD, -1,-2, 0, 3 }, /* classic chrome-inspired */
    { PS_STANDARD,  2,-2, 1, 3 }, /* classic negative-inspired */
    { PS_STANDARD,  0, 0, 0, 3 }, /* balanced */
    { PS_LANDSCAPE, 2, 3, 0, 4 }, /* vivid */
    { PS_STANDARD, -2,-1, 1, 2 }, /* soft portrait */
    { PS_STANDARD, -3,-2, 0, 2 }, /* soft cinema */
    { PS_MONO,      2, 0, 0, 4 }, /* fine mono */
    { PS_STANDARD, -1,-1, 2, 2 }, /* nostalgic */
    { PS_STANDARD, -2,-1, 0, 3 }, /* portrait 160 */
    { PS_STANDARD, -1,-1, 1, 3 }, /* portrait 400 */
    { PS_STANDARD,  1, 1, 2, 3 }, /* warm gold */
    { PS_LANDSCAPE, 1, 2, 0, 4 }, /* rich color */
    { PS_STANDARD,  2, 1, 1, 3 }, /* vintage slide */
    { PS_STANDARD,  1,-1,-2, 3 }, /* cool cinema */
    { PS_STANDARD,  0,-1,-1, 2 }, /* muted cinema */
    { PS_STANDARD,  2,-1, 2, 3 }, /* urban contrast */
    { PS_STANDARD, -1, 0, 1, 3 }, /* natural portrait */
    { PS_STANDARD,  1,-2, 2, 2 }, /* vintage */
    { PS_STANDARD, -3,-2, 1, 2 }, /* pastel */
    { PS_STANDARD,  3,-2, 0, 3 }, /* moody */
};
static const char *minh_names[] = {
    "Chrome look", "Negative look", "Balanced", "Vivid slide",
    "Soft portrait", "Soft cinema", "Fine mono", "Nostalgic",
    "Portrait 160", "Portrait 400", "Warm gold", "Rich color",
    "Vintage slide", "Cool cinema", "Muted cinema", "Urban contrast",
    "Natural skin", "Vintage warm", "Soft pastel", "Moody dark"
};

/* Existing ML overlay settings are used, not additional AF sensors.
 * These particular native menu entries have numerical values and no select
 * callback in the pinned upstream revision. */
static MENU_UPDATE_FUNC(minh_overlay_update)
{
    const char *name = (const char *) entry->priv;
    int v = menu_get_value_from_script("Overlay", name);
    MENU_SET_VALUE("%s", v < 0 ? "Unavailable" : v ? "ON" : "OFF");
    MENU_SET_ENABLED(v > 0);
}
static MENU_SELECT_FUNC(minh_overlay_toggle)
{
    const char *name = (const char *) priv;
    int v = menu_get_value_from_script("Overlay", name);
    if (v < 0) return;
    if (v == 0 && strcmp(name, "Global Draw") != 0 &&
        menu_get_value_from_script("Overlay", "Global Draw") == 0)
        menu_set_value_from_script("Overlay", "Global Draw", 1);
    menu_set_value_from_script("Overlay", name, v ? 0 : 1);
    (void) delta;
}

/* A recipe is applied only on deliberate selection of Apply. No lens motion,
 * exposure mode, aperture, shutter speed, ISO or white balance modification.
 * Settings affect Canon JPEG/rendering; not a Fujifilm LUT or RAW modification.
 * Run outside menu task, as recommended by the ML API. */
static void minh_apply_task(int index)
{
    if (index < 0 || index >= (int)(sizeof(minh_colors)/sizeof(minh_colors[0]))) return;
#ifdef CONFIG_PROP_REQUEST_CHANGE
    const struct minh_color_recipe *r = &minh_colors[index];
    int ps = r->ps;
    if (!prop_request_change_wait(PROP_PICTURE_STYLE, &ps, 4, 1000)) {
        NotifyBox(2500, "Minh: Picture Style not acknowledged");
        return;
    }
    msleep(100);
    lens_set_contrast(r->contrast); msleep(50);
    lens_set_sharpness(r->sharp); msleep(50);
    if (ps != PS_MONO) {
        lens_set_saturation(r->saturation); msleep(50);
        lens_set_color_tone(r->tone); msleep(50);
    }
    NotifyBox(2000, "Minh: recipe sent; check Canon settings");
#else
    NotifyBox(2000, "Minh: unavailable on this camera");
#endif
}
static MENU_SELECT_FUNC(minh_apply_select)
{
    (void)priv; (void)delta;
    run_in_separate_task(minh_apply_task, minh_recipe);
}
static struct menu_entry minh_menu[] = {
    { .name="Global Draw", .priv=(void *)"Global Draw", .select=minh_overlay_toggle, .update=minh_overlay_update, .icon_type=IT_ACTION, .help="Enable ML live view overlays." },
    { .name="MinhFocus", .priv=(void *)"Focus Peak", .select=minh_overlay_toggle, .update=minh_overlay_update, .icon_type=IT_ACTION, .help="Toggle native Focus Peaking; LiveView only." },
    { .name="Magic Zoom", .priv=(void *)"Magic Zoom", .select=minh_overlay_toggle, .update=minh_overlay_update, .icon_type=IT_ACTION, .help="Native focus magnification; LiveView." },
    { .name="Histogram", .priv=(void *)"Histogram", .select=minh_overlay_toggle, .update=minh_overlay_update, .icon_type=IT_ACTION, .help="Native exposure histogram." },
    { .name="Zebras", .priv=(void *)"Zebras", .select=minh_overlay_toggle, .update=minh_overlay_update, .icon_type=IT_ACTION, .help="Native clipping indicator." },
    { .name="MinhFilm", .priv=&minh_recipe, .max=19, .choices=minh_names, .help="Select one of 20 film-inspired JPEG recipes." },
    { .name="Apply recipe", .select=minh_apply_select, .icon_type=IT_ACTION, .help="Apply selected Canon Picture Style adjustments." },
};
static unsigned int filmos_init()
{
    /* Keep references so strict unused-function checks do not break the fork.
       Do not run the film-roll task, boot animation, HUD or playback hooks. */
    (void)config_from_core; (void)filmroll_init; (void)filmroll_task;
    menu_add("Minh", minh_menu, sizeof(minh_menu)/sizeof(minh_menu[0]));
    return 0;
}
static unsigned int filmos_deinit()
{
    menu_remove("Minh", minh_menu, sizeof(minh_menu)/sizeof(minh_menu[0]));
    return 0;
}
/* Return false to the M-Film core shim: native Magic Lantern menu and
   overlays remain enabled, no M-Film takeover of keys or UI. */
int filmos_key_used(struct event *event)
{
    (void)event; (void)handle_filmroll_keys;
    return 0;
}
int filmos_menu_open()
{
    (void)filmroll_menu_requested;
    return 0;
}
int filmos_overlays()
{
    (void)filmroll_overlays_active;
    return 0;
}

'''
s = s[:start] + replacement + s[end:]
p.write_text(s)
