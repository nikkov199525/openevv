# praat --run tools/measure/formants.praat /absolute/path/to/word.wav 5000
# Acoustic estimates at the centres of the analysis frames. Compare
# voiced intervals with the targets from EVV_KLATT_TAP.
form Measure a wave file
    sentence Wave
    positive Ceiling 5000
endform

Read from file: wave$
To Formant (burg): 0.005, 5, ceiling, 0.025, 50
count = Get number of frames
writeInfoLine: "seconds", tab$, "F1_Hz", tab$, "F2_Hz", tab$, "F3_Hz"
for frame from 1 to count
    t = Get time from frame number: frame
    f1 = Get value at time: 1, t, "Hertz", "Linear"
    f2 = Get value at time: 2, t, "Hertz", "Linear"
    f3 = Get value at time: 3, t, "Hertz", "Linear"
    appendInfoLine: fixed$ (t, 4), tab$, fixed$ (f1, 1), tab$, fixed$ (f2, 1), tab$, fixed$ (f3, 1)
endfor
