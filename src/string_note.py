"""The note, heard two ways, from the force the simulated hammer puts into the simulated C4 string.
bare string : each partial radiates like a thin cylinder shaken sideways (dipole). Free-field theory, no fit.
soundboard  : bridge force -> bank of plate-like modes. Average gain is set by the power the board takes
              (force^2 x mean mobility) times an assumed radiation efficiency. See ASSUMPTIONS."""
import os, json, numpy as np
from scipy.signal import resample_poly, fftconvolve
from scipy.io import wavfile
import action as A, build as B
SR=48000
ASSUMPTIONS=dict(note='C4 261.6 Hz, three strings lumped, 32 partials, 0.62 m, 1.0 mm steel',
  bridge_impedance_kg_s=1000.,          # order of magnitude for a mid-range bridge point
  radiation_efficiency='0.12*x/(1+x), x=f/1 kHz (assumed)', board_loss_factor=.022, board_mode_spacing_Hz=20.)
def board_ir(seed=4,T=.6):
    """modal soundboard impulse response, Pa at 1 m per N of bridge force"""
    g=np.random.default_rng(seed); t=np.arange(int(T*SR))/SR; f=[];x=55.
    while x<11000: f.append(x); x+=20.*g.uniform(.4,1.6)*(1+x/4000)
    f=np.array(f); h=np.zeros(len(t)); s=g.choice([-1,1],len(f))*g.uniform(.5,1.4,len(f)); eta=.022
    for fi,si in zip(f,s): h+=si*np.sqrt(np.gradient(f))[np.searchsorted(f,fi)]*np.exp(-np.pi*eta*fi*t)*np.sin(2*np.pi*fi*t)*fi**.5
    H=np.fft.rfft(h,1<<16)/1.; F=np.fft.rfftfreq(1<<16,1/SR); x=F/1000
    want=np.sqrt(np.maximum(1/ASSUMPTIONS['bridge_impedance_kg_s']*(.12*x/(1+x))*A.RHO*A.CAIR/(4*np.pi),1e-18))
    k=np.ones(400)/400; mean=np.sqrt(np.convolve(abs(H)**2,k,'same'))+1e-12       # keep the peaks, set the average (600 Hz window)
    H*=np.where(F<45,(F/45)**2,1)*want/mean*np.where(F>11000,np.exp(-(F-11000)/1500),1)
    h=np.fft.irfft(H)[:len(t)]; h[-2000:]*=np.linspace(1,0,2000); return h
def notes(r):
    fb=resample_poly(r['FH'][:,1],12,25); fr=resample_poly(r['FH'][:,2],12,25); t=np.arange(len(fb))/SR
    def tri(x,quick): # three strings a hair apart in pitch; one part dies faster (prompt sound / after-sound)
        d=[np.interp(t*(1+e),t,x) for e in(2.5e-4,-3.5e-4)]; return .5*x*np.exp(-quick*t)+.25*d[0]+.25*d[1]
    return fftconvolve(tri(fb,1.6),board_ir())[:len(fb)],tri(fr,0.)
def rms(x): return float(np.sqrt(np.mean(x**2)))
def main(rs=None):
    A.DTOUT=None; O=B.OUT; p=B.press(.04); os.makedirs(O,exist_ok=True)
    sims=dict(held=A.simulate(p+[(4.,10.6)],4.),choked=A.simulate(p+[(1.2,10.6)],1.2,force=8.,letoff=False),
        double=A.simulate(p+[(2.,10.6)],2.,check=False),damped=A.simulate(p+[(1.0,10.6),(1.12,-.3),(2.,-.3)],2.))
    out={}; b,s=notes(sims['held']); out['string_board'],out['string_alone']=b,s
    for k in('choked','double','damped'): out[k]=notes(sims[k])[0]
    i0=int(B.strikes(sims['held'])[0]['t']*SR); w=slice(i0,i0+SR)
    dB=20*np.log10(rms(b[w])/rms(s[w])); spl=lambda x:20*np.log10(rms(x[w])/2e-5)
    ref=.8/abs(b).max()
    for k,x in out.items():
        x=x[max(0,i0-240):].copy(); n=2400; x[-n:]*=np.linspace(1,0,n); y=x*ref
        wavfile.write(os.path.join(O,k+'.wav'),SR,(np.clip(y,-1,1)*(2**31-1)).astype(np.int32))
        if k=='string_alone': wavfile.write(os.path.join(O,'string_alone_boosted.wav'),SR,(y/abs(y).max()*.5*32767).astype(np.int16))
    def t60(x,d):
        e=np.array([rms(x[i:i+960]) for i in range(i0+960,len(x)-960,480)]); j=np.where(e<e.max()*10**(-d/20))[0]; return round(float(j[0]*.01),3) if len(j) else None
    st=B.strikes(sims['double']); T1=int(st[1]['t']*SR)
    info=dict(assumptions=ASSUMPTIONS,onset_in_files_s=.005,board_minus_bare_string_dB=round(dB,1),SPL_1m_board_dB=round(spl(b),1),SPL_1m_bare_string_dB=round(spl(s),1),
        scale='all .wav files share one absolute scale (string_board peak = 0.8), except string_alone_boosted.wav',choked_falls_20dB_after_s=t60(out['choked'],20),
        held_falls_20dB_after_s=t60(b,20),double_second_blow_after_s=round(st[1]['t']-st[0]['t'],3),double_speeds=[round(x['v'],2) for x in st],
        damped_damper_lands_s=round(B.events('full',sims['damped'])['damper_down']-i0/SR+.005,3))
    json.dump(info,open(os.path.join(O,'sound_info.json'),'w'),indent=1); print(json.dumps(info))
    return info
if __name__=='__main__': main()
