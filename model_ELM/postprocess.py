from netCDF4 import Dataset
import xarray as xr
import re,os,glob
import numpy as np
import matplotlib.pyplot as plt
from .branch_ensemble import extract_bounded_history

def do_dailytomonthly(values):
    dayspermonth=[31,28,31,30,31,30,31,31,30,31,30,31]
    npoints = len(values)
    nmonths = int(npoints/365*12)
    values_out = np.zeros([nmonths],float)
    index=0
    for m in range(0,nmonths):
        mind = m % 12
        values_out[m] = np.mean(values[index:index+dayspermonth[mind]])
        index = index+dayspermonth[mind]
    return values_out

def do_monthlytoannual(values):
    dayspermonth=[31,28,31,30,31,30,31,31,30,31,30,31]
    npoints = len(values)
    nyears = int(npoints/12)
    values_out = np.zeros([nyears],float)
    for y in range(0,nyears):
        values_out[y] = np.sum(values[y*12:(y+1)*12]*dayspermonth)/365
    return values_out

def do_timeaverage(values, nav):
   npoints = len(values)
   values_out = np.zeros([int(npoints/nav)],float)
   for t in range(0,int(npoints/nav)):
       values_out[t] = np.mean(values[t*nav:(t+1)*nav])
   return values_out

# -- Get sorted list of .nc files --
def sorted_h0_files(directory):
    files = glob.glob(os.path.join(directory, '*.elm.h0.*-01-01-00000.nc'))
    return sorted(files, key=lambda f: int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)))

#Plot ad and final spinup together
def plot_spinup(self, plotvars=[]):
    if not plotvars:
        # plotvars = ['NEE','TOTVEGC','TOTSOMC','GPP','NPP']
        # Added more variables by Tianyi
        plotvars = ['NEE','TOTVEGC','TOTSOMC','GPP','NPP','QRUNOFF','QDRAI','TWS']
    fn_dir = self.rundir
    ad_dir = self.rundir.replace(self.casename,self.dependcase)
    print(fn_dir)
    print(ad_dir)
    #Ignore first file
    files1 = sorted_h0_files(ad_dir)[1:]
    files2 = sorted_h0_files(fn_dir)[1:]

    # -- Load datasets --
    ds1 = xr.open_mfdataset(files1, combine='nested', concat_dim='time')
    ds2 = xr.open_mfdataset(files2, combine='nested', concat_dim='time')

    # -- Extract years from filenames --
    years1 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files1]
    years2 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files2]
    years2_offset = [y + max(years1) for y in years2]  # offset second series

    # -- Assign time coordinates --
    ds1 = ds1.assign_coords(time=years1)
    ds2 = ds2.assign_coords(time=years2_offset)

    # -- Concatenate datasets --
    ds_combined = xr.concat([ds1, ds2], dim='time')

    for v in plotvars:
    # -- Extract and spatially average NEE --
        vals = ds_combined[v]
        vals_mean = vals.mean(dim=('lndgrid'))  # or 'gridcell' if applicable
        ylabel = v
        if (v == 'NEE' or v == 'GPP' or v == 'NPP'):
            #Convert to gC/m2/yr
            vals_mean=abs(vals_mean)*24*3600*365
        if (v == 'NEE'):
            #Log scale
            vals_mean = np.log10(vals_mean)
            ylabel = "log10(NEE)"

        transition_year = max(years1)

        # -- Plotting --
        plt.figure(figsize=(10, 5))
        plt.plot(ds_combined['time'], vals_mean, marker='o')
        plt.title(v+" during spinup")
        plt.xlabel("Year")
        plt.ylabel(ylabel)
        # Horizontal line at y=0
        if (v == 'NEE'):
            plt.axhline(0, color='red', linestyle='--', label='NEE threshold (1 gC/m2/yr)')

        # Vertical line at transition between dirs
        plt.axvline(transition_year, color='blue', linestyle=':', label=f'Spinup transition')

        plt.grid(True)
        os.system('mkdir -p '+self.rundir+'/../diagnostics')
        plt.savefig(self.rundir+'/../diagnostics/spinup_plot_'+v+'.png')
        
#Plot ad spinup together
def plot_adspinup(self, plotvars=[]):
    if not plotvars:
        # plotvars = ['NEE','TOTVEGC','TOTSOMC','GPP','NPP']
        # Added more variables by Tianyi
        plotvars = ['NEE','TOTVEGC','TOTSOMC','TOTSOMN','BTRAN','GPP','NPP','QRUNOFF','QDRAI','TWS','QINFL']

    ad_dir = self.rundir
    print(ad_dir)
    #Ignore first file
    files1 = sorted_h0_files(ad_dir)[1:]

    # -- Load datasets --
    ds1 = xr.open_mfdataset(files1, combine='nested', concat_dim='time')

    # -- Extract years from filenames --
    years1 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files1]

    # -- Assign time coordinates --
    ds1 = ds1.assign_coords(time=years1)

    for v in plotvars:
    # -- Extract and spatially average NEE --
        vals = ds1[v]
        vals_mean = vals.mean(dim=('lndgrid'))  # or 'gridcell' if applicable
        ylabel = v
        if (v == 'NEE' or v == 'GPP' or v == 'NPP'):
            #Convert to gC/m2/yr
            vals_mean=abs(vals_mean)*24*3600*365
        if (v == 'NEE'):
            #Log scale
            vals_mean = np.log10(vals_mean)
            ylabel = "log10(NEE)"

        transition_year = max(years1)

        # -- Plotting --
        plt.figure(figsize=(10, 5))
        plt.plot(ds1['time'], vals_mean, marker='o')
        plt.title(v+" during spinup")
        plt.xlabel("Year")
        plt.ylabel(ylabel)
        # Horizontal line at y=0
        if (v == 'NEE'):
            plt.axhline(0, color='red', linestyle='--', label='NEE threshold (1 gC/m2/yr)')

        plt.grid(True)
        os.system('mkdir -p '+self.rundir+'/../diagnostics')
        plt.savefig(self.rundir+'/../diagnostics/ad_spinup_plot_'+v+'.png')

# Tianyi Hu added for ensemble spinup
def plot_adspinup_ensemble(self, plotvars=[]):
    if not plotvars:
        plotvars = ['NEE','TOTSOMC','TOTSOMN','GPP','NPP']
    percentiles=[1, 5, 25, 50, 75, 95, 99]
    line_styles = {
        1:  {'linestyle': '--', 'color': 'black',  'linewidth': 1},
        99: {'linestyle': '--', 'color': 'black',  'linewidth': 1},
        5:  {'linestyle': '-.', 'color': 'black', 'linewidth': 1},
        95: {'linestyle': '-.', 'color': 'black', 'linewidth': 1},
        25: {'linestyle': ':',  'color': 'black','linewidth': 1},
        75: {'linestyle': ':',  'color': 'black','linewidth': 1},
        50: {'linestyle': '-',  'color': 'black',   'linewidth': 1.5},  # Bold line
    }
    data_var = {}
    for ens in range(self.np_ensemble):
        
        gst=str(100000+int(ens+1))
        ad_dir = str(os.path.abspath(self.runroot)+'/UQ/'+self.casename+'/g'+gst[1:])
        print(ad_dir)
        files1 = sorted_h0_files(ad_dir)[1:]

        ds1 = xr.open_mfdataset(files1, combine='nested', concat_dim='time')
        years1 = [int(re.search(r'\.(\d+)-01-01-00000\.nc', f).group(1)) for f in files1]
        ds1 = ds1.assign_coords(time=years1)

        for v in plotvars:
            vals_mean = ds1[v].mean(dim=('lndgrid'))
            if (v == 'NEE' or v == 'GPP' or v == 'NPP'):
                #Convert to gC/m2/yr
                vals_mean=abs(vals_mean)*24*3600*365
            if (v == 'NEE'):
                #Log scale
                vals_mean = np.log10(vals_mean)
                ylabel = "log10(NEE)"
            if ens == 0:
                data_var[v] = [vals_mean]
            else:
                data_var[v].append(vals_mean)

        ds1.close()

    for v in plotvars:

        data_ens = xr.concat(data_var[v], dim="ensemble")
        print(data_ens.shape)
        
        # percentile_values = np.nanpercentile(data_ens.values, percentiles, axis=0)
        # -- Plotting --
        plt.figure(figsize=(10, 5))
        # for i, p in enumerate(percentiles):
        #     style = line_styles[p]
        #     plt.plot(data_ens['time'],
        #              percentile_values[i, :],
        #              linestyle=style['linestyle'],
        #              color=style['color'],
        #              linewidth=style['linewidth'],
        #              label=f'{p}th Percentile', alpha=0.5)
        for p in range(data_ens.shape[0]):
            plt.plot(data_ens['time'],
                     data_ens.values[p, :],
                     marker='o',
                     color='blue',
                     linewidth=1,
                     alpha=0.5)
        plt.title(v+" during spinup")
        plt.xlabel("Year")
        plt.ylabel(v)
        # Horizontal line at y=0
        if (v == 'NEE'):
            plt.axhline(0, color='red', linestyle='--', label='NEE threshold (1 gC/m2/yr)')
        plt.legend(frameon=False)
        plt.grid(True)
        os.system('mkdir -p '+self.rundir+'/../diagnostics')
        print(self.rundir)
        plt.savefig(self.rundir+'/../diagnostics/ad_spinup_ens_plot_'+v+'.png')
        

def postprocess(self, var, index=0, gindex=0, startyear=-1, endyear=9999, hnum=0, \
        dailytomonthly=False, annualmean=False,  meanseasonalcycle=False, \
        xindex=0,yindex=0, ens_num=0, plot=False, write_output=True):
    if (ens_num > 0):
        gst = str(100000+ens_num)[1:]
        rundir = self.rundir_UQ+'/g'+gst
    else:
        rundir = self.rundir
    os.chdir(rundir)
    lnd_in = open('./lnd_in')
    #Get history file info from lnd_in
    for s in lnd_in:
        if (s.split('=')[0].strip() == 'hist_mfilt'):
            hist_mfilt = int((s.split('=')[1].strip()).split(',')[hnum].strip())
        if (s.split('=')[0].strip() == 'hist_nhtfrq'):
            hist_nhtfrq = int((s.split('=')[1].strip()).split(',')[hnum].strip())
    lnd_in.close()
    if (hist_nhtfrq == 0):
      nperyear=12
    else:
      nperyear = abs(8760/hist_nhtfrq)
    if getattr(self, 'strict_member_paths', False) and hist_nhtfrq == -1:
        extract_bounded_history(rundir, self.casename, var.split('_pft')[0],
                                hnum, startyear, endyear)
    else:
        file_list_all = np.sort(glob.glob(self.casename+'.elm.h'+str(hnum)+'.*.nc'))
        file_list = []
        # Legacy extraction path retained for ordinary OLMT cases.
        for f in file_list_all:
            if (hist_nhtfrq == 0):
                yr = int(f.split('-')[-2][-4:])
            else:
                yr = int(f.split('-')[-4][-4:])
            if (startyear < 0):
                startyear = yr
            if (endyear >= 9999):
                lastyr = yr
            if (yr >= startyear and yr <= endyear):
                file_list.append(f)
        if (endyear >= 9999):
            endyear=lastyr
            if (nperyear != 12):
              file_list = file_list[:-1]
        os.system('ncrcat -O -v '+var.split('_pft')[0]+' '+' '.join(file_list)+' '+var+'.nc')
    myoutput = Dataset(var+'.nc','r')
    units = myoutput[var.split('_pft')[0]].units
    #change flux units
    factor = 1.0
    if (not getattr(self, 'strict_member_paths', False) and
            (units == 'gC/m^2/s' or units == 'gN/m^2/s' or units == 'gP/m^2/s')):
        nutrient = units[1]
        if annualmean:
            units = 'g'+nutrient+'/m^2/yr'
            factor = 24*3600*365.
        else:
            units = 'g'+nutrient+'/m^2/day'
            factor = 24*3600
    if (not getattr(self, 'strict_member_paths', False) and units == 'mm/s'):
        if annualmean:
            units = 'mm/yr'
            factor = 24*3600*365.
        else:
            units = 'mm/day'
            factor = 24*3600

    if (myoutput[var.split('_pft')[0]][:].ndim == 4):
      #2D output with vertical structure
      values = myoutput[var.split('_pft')[0]][:,index,yindex,xindex]*factor
    elif (myoutput[var.split('_pft')[0]][:].ndim == 3):
      #2D output or 1D output with vertical structure (currently assumes 1D)
      values = myoutput[var.split('_pft')[0]][:,index,gindex]*factor
    else:
      #1D output (unstructured grid)
      values = myoutput[var.split('_pft')[0]][:,gindex]*factor
      if ('_pft' in var):  #PFT-level output
          values = myoutput[var.split('_pft')[0]][:,index]*factor

    if (dailytomonthly and hist_nhtfrq == -24):
      values_out = do_dailytomonthly(values)
      nperyear_out = 12
    elif (annualmean):
      if (hist_nhtfrq == 0):
          values_out = do_monthlytoannual(values)
      else:
          if (nperyear >= 1):
            values_out = do_timeaverage(values, int(nperyear))
      nperyear_out = 1
    else:
        #no averaging requested
        values_out = values[:]
        nperyear_out = nperyear
    var_out = var
    if ('_pft' in var):
        var_out = var_out+str(index)
    taxis = np.zeros([len(values_out)],float)
    for t in range(0,len(values_out)):
        taxis[t] = startyear+t/nperyear_out
    if (write_output):
        if (ens_num > 0 and not var_out in self.output):
            self.output[var_out] = np.zeros([len(values_out),self.nsamples],float)
        if (ens_num > 0):
            self.output[var_out][:,ens_num-1] = values_out
        else:
            self.output[var_out]=values_out
        self.output['taxis'] = taxis
        if (plot):
            os.system('mkdir -p '+self.rundir+'/../diagnostics')
            plt.plot(self.output['taxis'],self.output[var_out],'k')
            plt.ylabel(var_out+' ('+units+')')
            plt.xlabel('Years')
            plt.legend([var_out])
            plt.tight_layout()
            plt.savefig(self.rundir+'/../diagnostics/plot_'+var_out+'_'+str(startyear)+'-'+str(endyear)+'.png')
            plt.close()
    return values_out, var_out, taxis
