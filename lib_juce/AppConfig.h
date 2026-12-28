/*
    The settings that JUCE is built with.

    Everything which includes a JUCE header must see the same settings as the
    pijuce library was built with, so include lib_juce/juce.h, or this file
    before any other JUCE header.  Don't make copies of this file.

    It is also included in JUCE's own C files, so it can't contain C++.
*/

#ifndef EIGEND_JUCE_APPCONFIG_H
#define EIGEND_JUCE_APPCONFIG_H

#include <picross/pic_config.h>

#define JUCE_GLOBAL_MODULE_SETTINGS_INCLUDED 1

#define JUCE_MODULE_AVAILABLE_juce_audio_basics                 1
#define JUCE_MODULE_AVAILABLE_juce_audio_devices                1
#define JUCE_MODULE_AVAILABLE_juce_audio_formats                1
#define JUCE_MODULE_AVAILABLE_juce_audio_processors             1
#define JUCE_MODULE_AVAILABLE_juce_audio_processors_headless    1
#define JUCE_MODULE_AVAILABLE_juce_audio_utils                  1
#define JUCE_MODULE_AVAILABLE_juce_core                         1
#define JUCE_MODULE_AVAILABLE_juce_data_structures              1
#define JUCE_MODULE_AVAILABLE_juce_events                       1
#define JUCE_MODULE_AVAILABLE_juce_graphics                     1
#define JUCE_MODULE_AVAILABLE_juce_gui_basics                   1
#define JUCE_MODULE_AVAILABLE_juce_gui_extra                    1

#define JUCE_STANDALONE_APPLICATION 1

#define JUCE_ASIO 1
#define JUCE_WASAPI 1
#define JUCE_DIRECTSOUND 1
#define JUCE_ALSA 1
#define JUCE_JACK 0
#define JUCE_USE_CDREADER 0
#define JUCE_USE_CDBURNER 0

#define JUCE_USE_FLAC 0
#define JUCE_USE_OGGVORBIS 0
#define JUCE_USE_OPUS 0
#define JUCE_USE_MP3AUDIOFORMAT 0
#define JUCE_USE_LAME_AUDIO_FORMAT 0
#define JUCE_USE_WINDOWS_MEDIA_FORMAT 0

/*
    JUCE has its own copy of the VST3 SDK.  The headers for VST2 are not in
    JUCE, and Steinberg no longer gives them out, so VST2 plugins can only be
    used if you already have the headers in the steinberg directory.
*/
#ifndef PI_LINUX
#if defined(__has_include)
#if __has_include(<pluginterfaces/vst2.x/aeffectx.h>)
#define JUCE_PLUGINHOST_VST 1
#endif
#endif
#define JUCE_PLUGINHOST_VST3 1
#endif

#ifdef PI_MACOSX
#define JUCE_PLUGINHOST_AU 1
#endif

#ifndef JUCE_PLUGINHOST_VST
#define JUCE_PLUGINHOST_VST 0
#endif

#define JUCE_DONT_AUTOLINK_TO_WIN32_LIBRARIES 1

#define JUCE_USE_CURL 0
#define JUCE_WEB_BROWSER 0
#define JUCE_USE_CAMERA 0

/* EigenD's dialogs, menus and file choosers wait for their answer */
#define JUCE_MODAL_LOOPS_PERMITTED 1

/* JUCE is a shared library: SConscript defines JUCE_DLL_BUILD when building it */
#ifndef JUCE_DLL_BUILD
#define JUCE_DLL 1
#endif

/* without this JUCE has a different layout, and checks its assertions */
#ifndef NDEBUG
#define NDEBUG 1
#endif

#endif
