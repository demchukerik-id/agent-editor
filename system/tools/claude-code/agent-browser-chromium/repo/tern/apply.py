"""Apply Tern's branding to a Chromium source tree.

Each edit names the exact text it expects, so a Chromium release that moved the
code fails here, loudly, instead of producing a half-branded browser.

Usage: python -I apply.py <chromium src dir>
"""
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = 'Tern'

BRANDING = f"""COMPANY_FULLNAME={NAME}
COMPANY_SHORTNAME={NAME}
PRODUCT_FULLNAME={NAME}
PRODUCT_SHORTNAME={NAME}
PRODUCT_INSTALLER_FULLNAME={NAME} Installer
PRODUCT_INSTALLER_SHORTNAME={NAME} Installer
COPYRIGHT=Copyright @LASTCHANGE_YEAR@ The {NAME} Authors and The Chromium Authors. All rights reserved.
MAC_BUNDLE_ID=dev.tern.Tern
MAC_CREATOR_CODE=Tern
MAC_TEAM_ID=
"""

# (file, expected text, replacement). Own identity on Windows, so Tern never
# shares registry keys, file associations or the default profile folder with
# an installed Chromium.
EDITS = [
    ('chrome/install_static/chromium_install_modes.h', [
        ('kProductPathName[] = L"Chromium"', f'kProductPathName[] = L"{NAME}"'),
        ('.base_app_name = L"Chromium"', f'.base_app_name = L"{NAME}"'),
        ('.base_app_id = L"Chromium"', f'.base_app_id = L"{NAME}"'),
        ('.browser_prog_id_prefix = L"ChromiumHTM"', '.browser_prog_id_prefix = L"TernHTM"'),
        ('L"Chromium HTML Document"', f'L"{NAME} HTML Document"'),
        ('.direct_launch_url_scheme = "chromium"', '.direct_launch_url_scheme = "tern"'),
        ('.pdf_prog_id_prefix = L"ChromiumPDF"', '.pdf_prog_id_prefix = L"TernPDF"'),
        ('L"Chromium PDF Document"', f'L"{NAME} PDF Document"'),
        # Active Setup GUID {7D2B3E1D-...} -> Tern's own.
        ('L"{7D2B3E1D-D096-4594-9D8F-A6667F12E0AC}"', 'L"{4E8B6A52-3C1F-4D7A-9B25-6F0E2D9C7A31}"'),
        # Toast activator CLSID {635EFA6F-08D6-4EC9-BD14-8A0FDE975159} -> Tern's own.
        ('.toast_activator_clsid = {0x635EFA6F,\n                                  0x08D6,\n                                  0x4EC9,\n'
         '                                  {0xBD, 0x14, 0x8A, 0x0F, 0xDE, 0x97, 0x51,\n                                   0x59}}',
         '.toast_activator_clsid = {0x2B7C9E14,\n                                  0x6A3D,\n                                  0x4F58,\n'
         '                                  {0x8E, 0x21, 0x5C, 0x9A, 0x07, 0xB3, 0xD4,\n                                   0x6F}}'),
    ]),
    # Top bar: the editor's navy (#1b202a) as the default theme colour (V1).
    # Only the default changes, so a user can still pick another colour.
    ('chrome/browser/themes/theme_service.cc', [
        ('registry->RegisterIntegerPref(prefs::kUserColor, SK_ColorTRANSPARENT);',
         'registry->RegisterIntegerPref(prefs::kUserColor,\n'
         '                               SkColorSetRGB(0x1b, 0x20, 0x2a));  // Tern'),
    ]),
    # No "Google API keys are missing" bar at every start: Tern ships without
    # Google keys on purpose (web sign-in to Google sites does not need them).
    ('chrome/browser/ui/startup/infobar_utils.cc', [
        ('if (!google_apis::HasAPIKeyConfigured()) {',
         'if (!google_apis::HasAPIKeyConfigured() &&\n'
         '      base::CommandLine::ForCurrentProcess()->HasSwitch(\n'
         '          "tern-show-api-keys-infobar")) {'),
    ]),
]

# Tern's look (the Agent Editor browser page): square tabs and fields, a mono
# font, steel hairlines, corner brackets on the focused address field, and the
# theme + new-tab page that ship in tern-ui/ next to chrome.exe (tern/ui).
STEEL, STEEL_ON = 'SkColorSetRGB(0x3B, 0x47, 0x54)', 'SkColorSetRGB(0x56, 0x69, 0x7A)'
BRACKETS = ''.join(
    f'      canvas->FillRect(gfx::Rect({x}, {y}, {w}, {h}), tern_accent);\n'
    for x, y, w, h in [('b.x()', 'b.y()', 'a', '1'), ('b.x()', 'b.y()', '1', 'a'),
                       ('b.right() - a', 'b.y()', 'a', '1'), ('b.right() - 1', 'b.y()', '1', 'a'),
                       ('b.x()', 'b.bottom() - 1', 'a', '1'), ('b.x()', 'b.bottom() - a', '1', 'a'),
                       ('b.right() - a', 'b.bottom() - 1', 'a', '1'), ('b.right() - 1', 'b.bottom() - a', '1', 'a')])
UI_EDITS = [
    ('chrome/browser/ui/tabs/tab_style.cc', [
        ('int TabStyle::GetTopCornerRadius() const {\n  return 10;',
         'int TabStyle::GetTopCornerRadius() const {\n  return 3;  // Tern: square tabs'),
        # 3 keeps the tab overlap at 0 (2 * radius - separator 6), so tabs sit side by side.
        ('int TabStyle::GetBottomCornerRadius() const {\n  return 12;',
         'int TabStyle::GetBottomCornerRadius() const {\n  return 3;  // Tern'),
    ]),
    ('chrome/browser/ui/layout_constants.cc', [
        ('return 34 + GetLayoutConstant(LayoutConstant::kTabstripToolbarOverlap);',
         'return 28 + GetLayoutConstant(LayoutConstant::kTabstripToolbarOverlap);  // Tern'),
        ('case LayoutConstant::kToolbarButtonHeight:\n      return touch_ui ? 48 : 34;',
         'case LayoutConstant::kToolbarButtonHeight:\n      return touch_ui ? 48 : 28;  // Tern'),
        ('case LayoutConstant::kLocationBarHeight:\n      return touch_ui ? 36 : 34;',
         'case LayoutConstant::kLocationBarHeight:\n      return touch_ui ? 36 : 28;  // Tern'),
        ('case LayoutConstant::kLocationBarChildCornerRadius:\n      return 12;',
         'case LayoutConstant::kLocationBarChildCornerRadius:\n      return 2;  // Tern'),
    ]),
    ('chrome/browser/ui/views/tabs/tab/tab_title.cc', [
        ('#include "ui/base/metadata/metadata_impl_macros.h"\n',
         '#include "ui/base/metadata/metadata_impl_macros.h"\n#include "ui/gfx/font_list.h"  // Tern\n'),
        ('  SetText(CoreTabHelper::GetDefaultTitle());\n',
         '  SetText(CoreTabHelper::GetDefaultTitle());\n'
         '  SetFontList(gfx::FontList("Consolas, 12px"));  // Tern: mono tab titles\n'),
    ]),
    ('chrome/browser/ui/views/location_bar/location_bar_view.cc', [
        ('#include "chrome/browser/ui/color/chrome_color_id.h"\n',
         '#include "chrome/browser/ui/color/chrome_color_id.h"\n'
         '#include "base/no_destructor.h"  // Tern\n#include "ui/gfx/font_list.h"  // Tern\n'),
        ('  const gfx::FontList& font_list = typography_provider.GetFont(\n'
         '      CONTEXT_OMNIBOX_PRIMARY, views::style::STYLE_PRIMARY);',
         '  // Tern: the address in the mono font.\n'
         '  static const base::NoDestructor<gfx::FontList> tern_font("Consolas, 14px");\n'
         '  const gfx::FontList& font_list = *tern_font;'),
        # Square field with a steel hairline instead of a pill without a border.
        ('  return ChromeLayoutProvider::Get()->GetCornerRadiusMetric(\n'
         '      views::Emphasis::kMaximum, size);\n}',
         '  return 2;  // Tern: square address field\n}'),
        ('  SkColor border_color = SK_ColorTRANSPARENT;\n  if (high_contrast) {',
         '  SkColor border_color = color_provider->GetColor(kColorLocationBarBorder);  // Tern\n  if (high_contrast) {'),
        # No focus ring: corner brackets instead (OnPaintBorder below).
        ('    views::FocusRing::Get(this)->SetOutsetFocusRingDisabled(true);\n'
         '    views::InstallPillHighlightPathGenerator(this);',
         '    views::FocusRing::Get(this)->SetOutsetFocusRingDisabled(true);\n'
         '    views::FocusRing::Get(this)->SetHaloThickness(0);  // Tern\n'
         '    views::InstallRoundRectHighlightPathGenerator(this, gfx::Insets(), 2);'),
        ('  if (!is_popup_mode_) {\n    return;  // The border is painted by our Background.\n  }',
         '  if (!is_popup_mode_) {\n'
         '    // The border is painted by our Background. Tern: while the field has\n'
         '    // focus, accent corner brackets mark it (the Agent Editor look).\n'
         '    if (omnibox_view_ && omnibox_view_->HasFocus()) {\n'
         '      const gfx::Rect b = GetLocalBounds();\n'
         '      const SkColor tern_accent = SkColorSetRGB(0x7C, 0xC8, 0xEA);\n'
         '      const int a = 7;\n' + BRACKETS +
         '    }\n    return;\n  }'),
    ]),
    ('chrome/browser/ui/views/toolbar/toolbar_button.cc', [
        ('int ToolbarButton::GetRoundedCornerRadius() const {\n'
         '  return ChromeLayoutProvider::Get()->GetCornerRadiusMetric(\n'
         '      views::Emphasis::kMaximum, GetTargetSize());\n}',
         'int ToolbarButton::GetRoundedCornerRadius() const {\n  return 3;  // Tern: square toolbar buttons\n}'),
    ]),
    # The active tab always gets its outline (normally only when it barely
    # contrasts with the frame), so it joins the toolbar like the mockup's tab.
    ('chrome/browser/ui/views/frame/browser_view.cc', [
        ('  return contrast_ratio < kMinimumActiveTabContrastRatio;',
         '  return contrast_ratio < 100.0f;  // Tern: always (was kMinimumActiveTabContrastRatio)'),
    ]),
    ('chrome/browser/ui/color/chrome_color_mixer.cc', [
        ('  // Apply high contrast recipes if necessary.\n  if (!ShouldApplyHighContrastColors(key)) {',
         '  // Tern: steel hairlines (address field, active tab outline).\n'
         f'  mixer[kColorLocationBarBorder] = {{{STEEL}}};\n'
         f'  mixer[kColorTabStrokeFrameActive] = {{{STEEL_ON}}};\n'
         f'  mixer[kColorTabStrokeFrameInactive] = {{{STEEL}}};\n\n'
         '  // Apply high contrast recipes if necessary.\n  if (!ShouldApplyHighContrastColors(key)) {'),
    ]),
    ('chrome/browser/ui/color/material_chrome_color_mixer.cc', [
        ('  mixer[kColorToolbarContentAreaSeparator] = {ui::kColorSysSurfaceVariant};',
         f'  mixer[kColorToolbarContentAreaSeparator] = {{{STEEL}}};  // Tern: hairline'),
    ]),
    # Load the look (tern-ui/theme and tern-ui/newtab next to chrome.exe) at
    # every start, the same way --load-extension does, in every profile.
    ('chrome/browser/extensions/extension_service.cc', [
        ('#include "extensions/browser/unpacked_installer.h"\n',
         '#include "extensions/browser/unpacked_installer.h"\n'
         '#include "base/base_paths.h"  // Tern\n#include "base/path_service.h"  // Tern\n'),
        ('  if (load_command_line_extensions) {\n'
         '    LoadExtensionsFromCommandLineFlag(switches::kLoadExtension);\n  }',
         '  if (load_command_line_extensions) {\n'
         '    LoadExtensionsFromCommandLineFlag(switches::kLoadExtension);\n'
         '    base::FilePath tern_exe_dir;\n'
         '    if (base::PathService::Get(base::DIR_EXE, &tern_exe_dir)) {\n'
         '      for (const char* tern_part : {"theme", "newtab"}) {\n'
         '        std::string tern_id;\n'
         '        UnpackedInstaller::Create(profile_)->LoadFromCommandLine(\n'
         '            tern_exe_dir.AppendASCII("tern-ui").AppendASCII(tern_part),\n'
         '            &tern_id, /*only_allow_apps=*/false);\n'
         '      }\n    }\n  }'),
    ]),
]
# The tab-search button shows a globe (the user, 2026-12-04: "this icon should act like this icon"; it still opens
# tab search). Every place that sets that button's picture.
GLOBE = 'vector_icons::kGlobeIcon'
UI_EDITS += [
    ('chrome/browser/ui/browser_actions.cc', [
        ("""          organizer_panel::IsOrganizerPanelFeatureEnabled()
              ? (features::IsRoundedIconsEnabled() ? kManageSearchIcon
                                                   : kTabSearchTabStripOldIcon)
              : (features::IsRoundedIconsEnabled()
                     ? vector_icons::kKeyboardArrowDownIcon
                     : vector_icons::kExpandMoreOldIcon))""",
         f"          {GLOBE})  // Tern: globe"),
        ("""            .SetImage(ui::ImageModel::FromVectorIcon(
                features::IsRoundedIconsEnabled() ? kManageSearchIcon
                                                  : kTabSearchTabStripOldIcon,
                ui::kColorIcon))""",
         f"""            .SetImage(ui::ImageModel::FromVectorIcon(
                {GLOBE},  // Tern: globe
                ui::kColorIcon))"""),
    ]),
    ('chrome/browser/ui/views/tabs/shared/tab_strip_combo_button.cc', [
        ("""    GetEndButtonActionItem()->SetImage(ui::ImageModel::FromVectorIcon(
        use_vertical_strip_icon
            ? (features::IsRoundedIconsEnabled() ? kManageSearchIcon
                                                 : kTabSearchTabStripOldIcon)
            : (features::IsRoundedIconsEnabled()
                   ? vector_icons::kKeyboardArrowDownIcon
                   : vector_icons::kExpandMoreOldIcon)));""",
         f"""    (void)use_vertical_strip_icon;
    GetEndButtonActionItem()->SetImage(
        ui::ImageModel::FromVectorIcon({GLOBE}));  // Tern: globe"""),
    ]),
]
# The app menu (the three-dot button) is short: Extensions, Bookmarks, Downloads, History, Settings, Exit (the
# user, 2026-12-09, mockup redesign/mockups/browser-menu). Each opens its page. Chromium's own menu comes back with
# --tern-full-menu. Square sections and the mono font, like the rest of Tern.
UI_EDITS += [
    ('chrome/browser/ui/views/app_menu/action_app_menu_manager.cc', [
        ('#include "base/debug/profiler.h"\n',
         '#include "base/command_line.h"  // Tern\n#include "base/debug/profiler.h"\n'),
        ('void ActionAppMenuManager::AddBrowserActions(actions::ActionItem* root) {\n'
         '  AddNotificationActions(root);\n',
         'void ActionAppMenuManager::AddBrowserActions(actions::ActionItem* root) {\n'
         '  // Tern: a short menu, each entry opens its page.\n'
         '  if (!base::CommandLine::ForCurrentProcess()->HasSwitch("tern-full-menu")) {\n'
         '    AppMenuBuilder(root, browser_window_interface_,\n'
         '                   highlighted_menu_identifier_,\n'
         '                   kColorAppMenuYourChromeBackground,\n'
         '                   kColorAppMenuYourChromeForeground)\n'
         '        .AddSection(DisplayType::kSection, [](AppMenuBuilder& section) {\n'
         '          section\n'
         '              .AddAction(kActionManageExtensions,\n'
         '                         {.text_override = std::u16string(u"Extensions")})\n'
         '              .AddAction(kActionShowBookmarkManager,\n'
         '                         {.text_override = std::u16string(u"Bookmarks")})\n'
         '              .AddAction(kActionShowDownloadsPage)\n'
         '              .AddAction(kActionShowHistory)\n'
         '              .AddAction(kActionOptions)\n'
         '              .AddDivider()\n'
         '              .AddAction(kActionExit);\n'
         '        });\n'
         '    return;\n'
         '  }\n'
         '  AddNotificationActions(root);\n'),
    ]),
    ('chrome/browser/ui/views/app_menu/action_app_menu.cc', [
        ('#include "base/functional/callback_helpers.h"\n',
         '#include "base/functional/callback_helpers.h"\n'
         '#include "base/no_destructor.h"  // Tern\n#include "ui/gfx/font_list.h"  // Tern\n'),
        ('    return provider->GetCornerRadiusMetric(kActionAppMenuContainerCornerRadius);',
         '    return 2;  // Tern: square menu sections'),
        ('  return &views::TypographyProvider::Get().GetFont(views::style::CONTEXT_LABEL,\n'
         '                                                   views::style::STYLE_BODY_4);\n}',
         '  // Tern: menu rows in the mono font.\n'
         '  static const base::NoDestructor<gfx::FontList> tern_font("Consolas, 13px");\n'
         '  return tern_font.get();\n}'),
    ]),
]
# Native dialogs, bubbles and menus (the "Remove extension?" bubble, the user 2026-12-11): the editor's dark palette as
# the system colours in dark mode (they also feed the built-in pages), square corners, outlined buttons.
TERN_DARK = [('Surface', 0x12161F), ('Surface1', 0x151A24), ('Surface2', 0x171D28), ('Surface3', 0x1B222D), ('Surface4', 0x1E2632),
             ('Surface5', 0x202835), ('SurfaceVariant', 0x1B222D), ('Base', 0x12161F), ('BaseContainer', 0x12161F),
             ('BaseContainerElevated', 0x151A24), ('NeutralContainer', 0x151A24), ('OnSurface', 0xD6DDE3),
             ('OnSurfaceSubtle', 0x8F9AA5), ('OnSurfaceVariant', 0xAAB4BD), ('OnSurfaceSecondary', 0x8F9AA5),
             ('Primary', 0x7CC8EA), ('OnPrimary', 0x0E121A), ('PrimaryContainer', 0x17303D), ('OnPrimaryContainer', 0xCFEAF7),
             ('TonalContainer', 0x1A2632), ('OnTonalContainer', 0xEEF2F5), ('TonalOutline', 0x56697A), ('Divider', 0x2A3440),
             ('Outline', 0x56697A), ('NeutralOutline', 0x3B4651)]
UI_EDITS += [
    ('ui/color/sys_color_mixer.cc', [
        ('    AddThemedSysColorOverrides(mixer, key);\n  }\n}\n\n}  // namespace ui',
         '    AddThemedSysColorOverrides(mixer, key);\n  }\n\n'
         '  // Tern: the editor\'s dark palette for the whole browser UI.\n'
         '  if (dark_mode) {\n' +
         ''.join(f'    mixer[kColorSys{name}] = {{SkColorSetRGB(0x{v >> 16:02X}, 0x{(v >> 8) & 255:02X}, 0x{v & 255:02X})}};\n'
                 for name, v in TERN_DARK) +
         '  }\n}\n\n}  // namespace ui'),
    ]),
    ('ui/color/material_ui_color_mixer.cc', [
        ('  mixer[kColorButtonForegroundProminent] = {kColorSysOnPrimary};\n',
         '  mixer[kColorButtonForegroundProminent] = {kColorSysOnPrimary};\n'
         '  if (dark_mode) {\n'
         '    // Tern: buttons are outlined, not filled; bubbles get a steel line.\n'
         '    mixer[kColorButtonBackgroundProminent] = {kColorSysSurface};\n'
         '    mixer[kColorButtonBackgroundProminentFocused] = {kColorSysSurface};\n'
         '    mixer[kColorButtonForegroundProminent] = {kColorSysPrimary};\n'
         '    mixer[kColorButtonBackgroundTonal] = {kColorSysSurface};\n'
         '    mixer[kColorButtonBackgroundTonalFocused] = {kColorSysSurface};\n'
         '    mixer[kColorButtonForegroundTonal] = {kColorSysOnSurface};\n'
         '    mixer[kColorButtonBorder] = {kColorSysNeutralOutline};\n'
         '    mixer[kColorBubbleBorder] = {kColorSysOutline};\n'
         '  }\n'),
    ]),
    ('ui/views/controls/button/md_text_button.cc', [
        ('  } else if (style_ == ui::ButtonStyle::kProminent ||\n'
         '             style_ == ui::ButtonStyle::kText ||\n'
         '             style_ == ui::ButtonStyle::kTonal) {\n'
         '    stroke_color = SK_ColorTRANSPARENT;\n  }',
         '  } else if (style_ == ui::ButtonStyle::kText) {\n'
         '    stroke_color = SK_ColorTRANSPARENT;\n'
         '  } else if (style_ == ui::ButtonStyle::kProminent && !is_disabled) {\n'
         '    // Tern: the main action is outlined in its own text colour.\n'
         '    stroke_color =\n'
         '        color_provider->GetColor(ui::kColorButtonForegroundProminent);\n'
         '  }'),
    ]),
    ('ui/views/layout/layout_provider.cc', [
        ('  return GetCornerRadiusMetric(token, size);\n}\n\nint LayoutProvider::GetShadowElevationMetric',
         '  // Tern: square dialogs, bubbles, menus, buttons and fields.\n'
         '  return std::min(2, GetCornerRadiusMetric(token, size));\n}\n\nint LayoutProvider::GetShadowElevationMetric'),
        # the same for the two other ways a view asks for its corner size (Chrome's own bubbles, the extensions
        # menu, tooltips and pill buttons go through these)
        ('      return 4;\n    case Emphasis::kHigh:\n      return 8;\n    case Emphasis::kMaximum:\n'
         '      return std::min(size.width(), size.height()) / 2;\n',
         '      return 2;\n    case Emphasis::kHigh:\n      return 2;\n    case Emphasis::kMaximum:\n'
         '      return std::min(2, std::min(size.width(), size.height()) / 2);  // Tern\n'),
        ('    case ShapeSysTokens::kXSmall:\n      return 4;\n    case ShapeSysTokens::kSmall:\n      return 8;\n'
         '    case ShapeSysTokens::kMediumSmall:\n      return 12;\n    case ShapeSysTokens::kMedium:\n      return 16;\n'
         '    case ShapeSysTokens::kLarge:\n      return 24;\n    case ShapeSysTokens::kFull:\n'
         '      return std::min(size.width(), size.height()) / 2;\n',
         '    case ShapeSysTokens::kXSmall:\n    case ShapeSysTokens::kSmall:\n'
         '    case ShapeSysTokens::kMediumSmall:\n    case ShapeSysTokens::kMedium:\n'
         '    case ShapeSysTokens::kLarge:\n      return 2;  // Tern: square\n    case ShapeSysTokens::kFull:\n'
         '      return std::min(2, std::min(size.width(), size.height()) / 2);\n'),
    ]),
    # The tab's icon sits level with its title and close mark.
    ('chrome/browser/ui/views/tabs/tab.cc', [
        ('    favicon_bounds.set_size(icon_->GetPreferredSize());\n  }\n  icon_->SetBoundsRect(favicon_bounds);\n',
         "    favicon_bounds.set_size(icon_->GetPreferredSize());\n    // Tern: tabs are 6 px lower than Chromium's, so the icon is centred instead of hung from the top.\n    favicon_bounds.set_y(contents_rect.y() +\n                         Center(contents_rect.height(), favicon_bounds.height()));\n  }\n  icon_->SetBoundsRect(favicon_bounds);\n"),
    ]),
    # --tern-no-window-buttons: no minimize, maximize and close buttons (the editor's canvas card has its own).
    ('chrome/browser/ui/views/frame/browser_caption_button_container_win.cc', [
        ('#include "base/win/windows_version.h"\n',
         '#include "base/command_line.h"  // Tern\n#include "base/win/windows_version.h"\n'),
        ('void BrowserCaptionButtonContainer::UpdateButtons() {\n',
         'void BrowserCaptionButtonContainer::UpdateButtons() {\n  // Tern: shown as a card on the editor\'s canvas, which has its own close mark and is moved and sized by the card.\n  if (base::CommandLine::ForCurrentProcess()->HasSwitch("tern-no-window-buttons")) {\n    minimize_button_->SetVisible(false);\n    restore_button_->SetVisible(false);\n    maximize_button_->SetVisible(false);\n    close_button_->SetVisible(false);\n    return;\n  }\n'),
    ]),
    # No strip under the new tab page (the name of the extension that draws it, and a customize button).
    ('chrome/browser/ui/webui/new_tab_footer/new_tab_footer_ui.cc', [
        ('  registry->RegisterBooleanPref(prefs::kNtpFooterVisible, true);',
         '  registry->RegisterBooleanPref(prefs::kNtpFooterVisible, false);  // Tern'),
    ]),
]
# Tab groups (build A, plan docs/research/PLAN.md): each group is a tinted lane behind its tabs instead of a line
# under them, the group's badge is square and tinted with a light name, the close mark has room on its right, and
# the 9 group colours are Tern's (the agents' colours: plum, steel, olive, cherry, amber, sage, plus 3).
TERN_GROUP_PALETTE = '  mixer[kColorTabGroupTabStripFrameActiveGrey] = {SkColorSetRGB(0x5F, 0x6B, 0x74)};\n  mixer[kColorTabGroupTabStripFrameInactiveGrey] = {SkColorSetRGB(0x5F, 0x6B, 0x74)};\n  mixer[kColorTabGroupContextMenuGrey] = {SkColorSetRGB(0x5F, 0x6B, 0x74)};\n  mixer[kColorTabGroupTabStripFrameActiveBlue] = {SkColorSetRGB(0x6E, 0x86, 0xA0)};\n  mixer[kColorTabGroupTabStripFrameInactiveBlue] = {SkColorSetRGB(0x6E, 0x86, 0xA0)};\n  mixer[kColorTabGroupContextMenuBlue] = {SkColorSetRGB(0x6E, 0x86, 0xA0)};\n  mixer[kColorTabGroupTabStripFrameActiveRed] = {SkColorSetRGB(0xB0, 0x4A, 0x5A)};\n  mixer[kColorTabGroupTabStripFrameInactiveRed] = {SkColorSetRGB(0xB0, 0x4A, 0x5A)};\n  mixer[kColorTabGroupContextMenuRed] = {SkColorSetRGB(0xB0, 0x4A, 0x5A)};\n  mixer[kColorTabGroupTabStripFrameActiveYellow] = {SkColorSetRGB(0xC9, 0x8E, 0x3A)};\n  mixer[kColorTabGroupTabStripFrameInactiveYellow] = {SkColorSetRGB(0xC9, 0x8E, 0x3A)};\n  mixer[kColorTabGroupContextMenuYellow] = {SkColorSetRGB(0xC9, 0x8E, 0x3A)};\n  mixer[kColorTabGroupTabStripFrameActiveGreen] = {SkColorSetRGB(0x7A, 0x7F, 0x3A)};\n  mixer[kColorTabGroupTabStripFrameInactiveGreen] = {SkColorSetRGB(0x7A, 0x7F, 0x3A)};\n  mixer[kColorTabGroupContextMenuGreen] = {SkColorSetRGB(0x7A, 0x7F, 0x3A)};\n  mixer[kColorTabGroupTabStripFrameActivePink] = {SkColorSetRGB(0x7E, 0x4A, 0x6E)};\n  mixer[kColorTabGroupTabStripFrameInactivePink] = {SkColorSetRGB(0x7E, 0x4A, 0x6E)};\n  mixer[kColorTabGroupContextMenuPink] = {SkColorSetRGB(0x7E, 0x4A, 0x6E)};\n  mixer[kColorTabGroupTabStripFrameActivePurple] = {SkColorSetRGB(0x8E, 0x7C, 0xC3)};\n  mixer[kColorTabGroupTabStripFrameInactivePurple] = {SkColorSetRGB(0x8E, 0x7C, 0xC3)};\n  mixer[kColorTabGroupContextMenuPurple] = {SkColorSetRGB(0x8E, 0x7C, 0xC3)};\n  mixer[kColorTabGroupTabStripFrameActiveCyan] = {SkColorSetRGB(0x7F, 0xA0, 0x8A)};\n  mixer[kColorTabGroupTabStripFrameInactiveCyan] = {SkColorSetRGB(0x7F, 0xA0, 0x8A)};\n  mixer[kColorTabGroupContextMenuCyan] = {SkColorSetRGB(0x7F, 0xA0, 0x8A)};\n  mixer[kColorTabGroupTabStripFrameActiveOrange] = {SkColorSetRGB(0xB8, 0xA4, 0x6A)};\n  mixer[kColorTabGroupTabStripFrameInactiveOrange] = {SkColorSetRGB(0xB8, 0xA4, 0x6A)};\n  mixer[kColorTabGroupContextMenuOrange] = {SkColorSetRGB(0xB8, 0xA4, 0x6A)};\n'
UI_EDITS += [
    ('chrome/browser/ui/views/tabs/tab_group_underline.cc', [
        ('    : tab_group_views_(tab_group_views), group_(group), style_(style) {}\n',
         '    : tab_group_views_(tab_group_views), group_(group), style_(style) {\n'
         '  // Tern: the lane lies over its tabs\' area and must not take their clicks.\n'
         '  SetCanProcessEventsWithinSubtree(false);\n}\n'),
        ('  SkPath path = style_->GetUnderlinePath(GetLocalBounds());\n  cc::PaintFlags flags;\n'
         '  flags.setAntiAlias(true);\n  flags.setColor(tab_group_views_->GetGroupColor());\n'
         '  flags.setStyle(cc::PaintFlags::kFill_Style);\n  canvas->DrawPath(path, flags);\n',
         '  // Tern: a tinted lane behind the group\'s tabs instead of a line under them.\n'
         '  const SkColor tern_c = tab_group_views_->GetGroupColor();\n'
         '  const gfx::Rect b = GetLocalBounds();\n'
         '  canvas->FillRect(b, SkColorSetA(tern_c, 0x24));\n'
         '  const SkColor tern_line = SkColorSetA(tern_c, 0x6B);\n'
         '  canvas->FillRect(gfx::Rect(b.x(), b.y(), b.width(), 1), tern_line);\n'
         '  canvas->FillRect(gfx::Rect(b.x(), b.bottom() - 1, b.width(), 1), tern_line);\n'
         '  canvas->FillRect(gfx::Rect(b.x(), b.y() + 1, 1, b.height() - 2), tern_line);\n'
         '  canvas->FillRect(gfx::Rect(b.right() - 1, b.y() + 1, 1, b.height() - 2), tern_line);\n'),
        ('    return gfx::Insets::TLBR(0, -kStrokeThickness, 0, -kStrokeThickness);\n',
         '    return gfx::Insets();  // Tern: the lane ends at the tab\'s edge\n'),
        ('  return gfx::Rect(group_bounds.x(), y - kStrokeThickness, group_bounds.width(),\n'
         '                   kStrokeThickness);\n',
         '  // Tern: the lane spans the tabs\' height (2 px above the tab shape, down to the toolbar line).\n'
         '  const int tern_top = group_bounds.y() +\n'
         '                       GetLayoutConstant(LayoutConstant::kTabStripPadding) - 2;\n'
         '  return gfx::Rect(group_bounds.x(), tern_top, group_bounds.width(),\n'
         '                   y - tern_top);\n'),
    ]),
    ('chrome/browser/ui/views/tabs/z_orderable_tab_container_element.cc', [
        ('  if (header || underline) {\n', '  if (header) {  // Tern: the lane paints under the tabs\n'),
    ]),
    ('chrome/browser/ui/views/tabs/common/tab_group_style.cc', [
        ('  return in_focused_state ? kFocusedCornerRadius : kCornerRadius;\n',
         '  return in_focused_state ? kFocusedCornerRadius : 2;  // Tern: square badge\n'),
    ]),
    ('chrome/browser/ui/views/tabs/tab_group_header.cc', [
        ('  title_chip_->SetBackground(views::CreateRoundedRectBackground(color_, radii));\n',
         '  title_chip_->SetBackground(views::CreateRoundedRectBackground(\n'
         '      SkColorSetA(color_, 0x3D), radii));  // Tern: tinted, not filled\n'),
        ('      title_->SetEnabledColor(color_utils::GetColorWithMaxContrast(color_));\n',
         '      // Tern: light text in the group\'s colour\n'
         '      title_->SetEnabledColor(color_utils::AlphaBlend(SK_ColorWHITE, color_, 0.6f));\n'),
    ]),
    ('chrome/browser/ui/views/tabs/tab.cc', [
        ('  int close_x = contents_rect.right();\n',
         '  int close_x = contents_rect.right() - 5;  // Tern: room right of the close mark\n'),
    ]),
    ('chrome/browser/ui/color/chrome_color_mixer.cc', [
        ('    mixer[params.dialog_id] = {params.context_menu_id};\n  }\n',
         '    mixer[params.dialog_id] = {params.context_menu_id};\n  }\n'
         '  // Tern: the group colours (lanes, badges and the colour picker).\n' + TERN_GROUP_PALETTE),
    ]),
]
EDITS += UI_EDITS

# Generated icons (make_icons.py) -> paths in the Chromium tree.
ICONS = {
    'product_logo_16.png': ['chrome/app/theme/chromium/product_logo_16.png',
                            'chrome/app/theme/default_100_percent/chromium/product_logo_16.png'],
    'product_logo_24.png': ['chrome/app/theme/chromium/product_logo_24.png'],
    'product_logo_32.png': ['chrome/app/theme/default_100_percent/chromium/product_logo_32.png',
                            'chrome/app/theme/default_200_percent/chromium/product_logo_16.png'],
    'product_logo_48.png': ['chrome/app/theme/chromium/product_logo_48.png'],
    'product_logo_64.png': ['chrome/app/theme/chromium/product_logo_64.png',
                            'chrome/app/theme/default_200_percent/chromium/product_logo_32.png'],
    'product_logo_128.png': ['chrome/app/theme/chromium/product_logo_128.png'],
    'product_logo_256.png': ['chrome/app/theme/chromium/product_logo_256.png'],
    'tern.ico': ['chrome/app/theme/chromium/win/chromium.ico',
                 'chrome/app/theme/chromium/win/app_list.ico'],
}


def edit(src, rel, pairs):
    f = src / rel
    text = f.read_text(encoding='utf-8')
    for old, new in pairs:
        if new in text:
            continue  # already applied (a resumed build runs this again)
        if text.count(old) != 1:
            sys.exit(f'apply: expected text not found once in {rel}: {old[:60]!r}')
        text = text.replace(old, new)
    f.write_text(text, encoding='utf-8')


def main(src):
    src = Path(src)
    marker = src / '.tern_applied'
    if marker.exists():
        # A resumed work tree: branding is done; the look edits are idempotent
        # and may be newer than that tree, so they always run.
        for rel, pairs in UI_EDITS:
            edit(src, rel, pairs)
        print('apply: branding already applied, look edits checked')
        return
    (src / 'chrome/app/theme/chromium/BRANDING').write_text(BRANDING, encoding='utf-8')
    for rel, pairs in EDITS:
        edit(src, rel, pairs)
    icons = HERE / 'icons'
    for name, targets in ICONS.items():
        for rel in targets:
            if not (src / rel).exists():
                sys.exit(f'apply: icon target missing: {rel}')
            shutil.copyfile(icons / name, src / rel)
    subprocess.run([sys.executable, '-I', str(HERE / 'brand_strings.py'), str(src), NAME], check=True)
    marker.write_text(NAME)
    print('apply: Tern branding applied')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
