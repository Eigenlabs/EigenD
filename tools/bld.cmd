@call "%DXSDK_DIR%Utilities\bin\dx_setenv.cmd" x86

@if "%TOOLS%" == "" set TOOLS=tools

@rem set PI_PYTHON to build with a particular 32 bit python 3
if "%PI_PYTHON%" == "" goto launcher
    @"%PI_PYTHON%" %TOOLS%\scons.py -f %TOOLS%\SConstruct %1 %2 %3 %4 %5
    goto done

:launcher
    @py -3-32 %TOOLS%\scons.py -f %TOOLS%\SConstruct %1 %2 %3 %4 %5
    goto done

:done
