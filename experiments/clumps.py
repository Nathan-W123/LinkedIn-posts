"""List the largest clumps outside the planet and their orbits. usage: clumps.py RUN_DIR N_PARTICLES HOUR [HOUR ...]

A clump is a group of orbiting or escaping particles above 1000 kg/m^3 linked within 1.5 rock spacings.
"""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from moonio import *
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
m = 1.025 * M_EARTH / int(sys.argv[2])
fs = sorted(glob.glob(sys.argv[1] + '/impact/snap*'))
want = [float(a) for a in sys.argv[3:]]
for t in want:
    f=min(fs,key=lambda f:abs(int(f[-12:-4])/3600-t));s=read_snapshot(f)
    cls,i=classify(s,m,6.366,.8875*M_EARTH)
    print('t %.2f disk %.2f esc %.2f peri %.2f imp %.2f fe %.2f Mpl %.4f'%(s['t'],i['disk_moons'],i['escaped_moons'],i['disk_periapsis_moons'],i['disk_impactor_fraction'],i['disk_iron_fraction'],i['M_planet']))
    k=np.flatnonzero((cls>0)&(s['rho']>1e-3));x=np.stack([s[q][k] for q in 'xyz'],1).astype(float);v=np.stack([s[q][k] for q in('vx','vy','vz')],1).astype(float)
    P=cKDTree(x).query_pairs(1.5*(m/3.5e-3)**(1/3),output_type='ndarray')
    lab=connected_components(coo_matrix((np.ones(len(P)),P.T),shape=(len(k),)*2),directed=False)[1]
    pl=cls==0;X=np.stack([s[q] for q in 'xyz'],1).astype(float);V=np.stack([s[q] for q in('vx','vy','vz')],1).astype(float)
    c,w,M=X[pl].mean(0),V[pl].mean(0),m*pl.sum()
    for l in np.argsort(-np.bincount(lab))[:4]:
        g=lab==l;n=g.sum()
        if n<30: break
        d=x[g].mean(0)-c;u=v[g].mean(0)-w;r=np.linalg.norm(d);mu=G*(M+n*m);E=u@u/2-mu/r;h=np.cross(d,u);a=-mu/2/E;e=np.sqrt(max(0,1+2*E*(h@h)/mu**2))
        print('   clump n%d %.3f moons r %.1f a %.1f e %.2f peri %.1f apo %.1f fe %.2f imp %.2f'%(n,n*m/M_MOON,r,a,e,a*(1-e),a*(1+e),(s['mat'][k][g]==0).mean(),(s['body'][k][g]==1).mean()))
