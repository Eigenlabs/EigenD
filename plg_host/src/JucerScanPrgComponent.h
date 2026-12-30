/*
  ==============================================================================

  This is an automatically generated file created by the Jucer!

  Creation date:  25 Sep 2012 9:49:43am

  Be careful when adding custom code to these files, as only the code within
  the "//[xyz]" and "//[/xyz]" sections will be retained when the file is loaded
  and re-saved.

  Jucer version: 1.12

  ------------------------------------------------------------------------------

  The Jucer is part of the JUCE library - "Jules' Utility Class Extensions"
  Copyright 2004-6 by Raw Material Software ltd.

  ==============================================================================
*/

#ifndef __JUCER_HEADER_JUCERSCANPRGCOMPONENT_JUCERSCANPRGCOMPONENT_6E93F4EA__
#define __JUCER_HEADER_JUCERSCANPRGCOMPONENT_JUCERSCANPRGCOMPONENT_6E93F4EA__

//[Headers]     -- You can add your own extra header files here --
#include "juce.h"
//[/Headers]



//==============================================================================
/**
                                                                    //[Comments]
    An auto-generated component, created by the Jucer.

    Describe your class and how it works here!
                                                                    //[/Comments]
*/
class JucerScanPrgComponent  : public Component,
                               public Slider::Listener
{
public:
    //==============================================================================
    JucerScanPrgComponent ();
    ~JucerScanPrgComponent();

    //==============================================================================
    //[UserMethods]     -- You can add your own custom methods in this section.
    Label *getPluginLabel() { return plugin_label; }
    Label *getFormatLabel() { return format_label; }
    Slider *getProgressBar() { return slider; }
    //[/UserMethods]

    void paint (Graphics& g);
    void resized();
    void sliderValueChanged (Slider* sliderThatWasMoved);

    // Binary resources:
    static const char* textBoxB_png;
    static const int textBoxB_pngSize;
    static const char* textBoxBl_png;
    static const int textBoxBl_pngSize;
    static const char* textBoxBr_png;
    static const int textBoxBr_pngSize;
    static const char* textBoxInner_png;
    static const int textBoxInner_pngSize;
    static const char* textBoxL_png;
    static const int textBoxL_pngSize;
    static const char* textBoxR_png;
    static const int textBoxR_pngSize;
    static const char* textBoxT_png;
    static const int textBoxT_pngSize;
    static const char* textBoxTl_png;
    static const int textBoxTl_pngSize;
    static const char* textBoxTr_png;
    static const int textBoxTr_pngSize;


private:
    //[UserVariables]   -- You can add your own custom variables in this section.
    //[/UserVariables]

    //==============================================================================
    Slider* slider;
    Label* plugin_label;
    Label* format_label;
    Image cachedImage_textBoxTl_png;
    Image cachedImage_textBoxTr_png;
    Image cachedImage_textBoxBr_png;
    Image cachedImage_textBoxBl_png;
    Image cachedImage_textBoxL_png;
    Image cachedImage_textBoxR_png;
    Image cachedImage_textBoxB_png;
    Image cachedImage_textBoxT_png;
    Image cachedImage_textBoxInner_png;


    //==============================================================================
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR (JucerScanPrgComponent);
};


#endif   // __JUCER_HEADER_JUCERSCANPRGCOMPONENT_JUCERSCANPRGCOMPONENT_6E93F4EA__
