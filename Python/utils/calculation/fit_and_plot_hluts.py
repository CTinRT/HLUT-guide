# -*- coding: utf-8 -*-
"""
Fit and plot of HLUTs

% SPDX-License-Identifier: MIT
"""

import numpy as np
import math
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.legend_handler import HandlerBase


def main(datasheet, recon_type):
    # Initiate datasheet for HLUTs
    datasheet['HLUTs'] = {}

    # Initiate loop parameters for HLUT generation
    hluttype = ['head', 'body', 'avgdCT']  # the three parameter sets
    phantomtype = ['CT number (Head)', 'CT number (Body)', 'CT number (averaged)']  # respective phantom CT numbers
    ctnumbertype = ['ctn_calc_head', 'ctn_calc_body', 'ctn_calc_avgCT']  # respective calculated CT numbers

    # Fit CT numbers and generate HLUT
    for i in range(0, len(hluttype)):
        datasheet['HLUTs'][hluttype[i]] = {}
        (datasheet['HLUTs'][hluttype[i]]['ctn'], datasheet['HLUTs'][hluttype[i]][datasheet['output_parameter']]) = (
            hlut_fit(datasheet, phantomtype[i], ctnumbertype[i]))

    # Export HLUTs to txt files, saved in output folder
    hlut_export(datasheet, hluttype, recon_type)

    # Plot results, saved in output folder for SPR HLUT
    plot_hlut(datasheet, hluttype, recon_type)


def hlut_fit(datasheet, phantom_ctn, tabul_ctn):
    """
    Fit CT numbers and determine connection points
    Input:  datasheet  - Dictionary containing data from excel sheets
            phantom_ctn - CT numbers from head/body/avgd
            tabul_ctn - tabulated tissue CT numbers from head/body/avgd
    Output: cp_ctn, cp_spr - connection points (CTN, SPR)
    """

    # Load relevant data from datasheet
    rho_w = datasheet['Data_water']['rho_w']
    wi_w = datasheet['Data_water']['wi_w']
    zi_w = datasheet['Data_water']['zi_w']
    ai_w = datasheet['Data_water']['ai_w']

    # Initiate CT number and parameter (par) lists for each tissue group
    ctn_tiss_fat, ctn_tiss_soft, ctn_tiss_bone = [], [], []
    ctn_lung, ctn_fat, ctn_soft, ctn_bone = [], [], [], []
    par_lung, par_fat, par_soft, par_bone = [], [], [], []

    # Add CT numbers and parameters for the phantom inserts:
    if not (datasheet['output_parameter'] == 'MD'):
        indexlist = datasheet['PhantomInserts']['Tissue group']  # tissue grouping
        for i in range(len(indexlist)):
            if indexlist[i] == 1:
                ctn_lung.append(datasheet['CTnumbers'][phantom_ctn][i])
                par_lung.append(datasheet['PhantomInserts']['output'][i])
            elif indexlist[i] == 2:
                ctn_fat.append(datasheet['CTnumbers'][phantom_ctn][i])
                par_fat.append(datasheet['PhantomInserts']['output'][i])
            elif indexlist[i] == 3:
                ctn_soft.append(datasheet['CTnumbers'][phantom_ctn][i])
                par_soft.append(datasheet['PhantomInserts']['output'][i])
            elif indexlist[i] == 4:
                ctn_bone.append(datasheet['CTnumbers'][phantom_ctn][i])
                par_bone.append(datasheet['PhantomInserts']['output'][i])

    # Add calculated CT numbers from tabulated human tissues
    indexlist = datasheet['TabulatedHumanTissues']['Tissue group']  # tissue grouping
    for i in range(len(indexlist)):
        if indexlist[i] == 1:
            ctn_lung.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            par_lung.append(datasheet['TabulatedHumanTissues']['output'][i])
        elif indexlist[i] == 2:
            ctn_tiss_fat.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            ctn_fat.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            par_fat.append(datasheet['TabulatedHumanTissues']['output'][i])
        elif indexlist[i] == 3:
            ctn_tiss_soft.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            ctn_soft.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            par_soft.append(datasheet['TabulatedHumanTissues']['output'][i])
        elif indexlist[i] == 4:
            ctn_tiss_bone.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            ctn_bone.append(datasheet['TabulatedHumanTissues'][tabul_ctn][i])
            par_bone.append(datasheet['TabulatedHumanTissues']['output'][i])

    # Perform fit for each tissue group
    p_lung_soft = np.polyfit(ctn_lung + ctn_soft, par_lung + par_soft, 1)
    p_fat = np.polyfit(ctn_fat, par_fat, 1)
    p_bone = np.polyfit(ctn_bone, par_bone, 1)

    # Define connection points, following Table S1.4
    cp_ctn_lung = [-1024, -999, -950, np.round(min(ctn_tiss_fat) - 60)]  # contains air
    cp_ctn_fat = [np.round(min(ctn_tiss_fat) - 40), -30]
    cp_ctn_soft = [0, np.round(max(ctn_tiss_soft)) + 10]
    if max(ctn_bone) > 2000:
        cp_ctn_bone = [np.round(min(ctn_tiss_bone) + 50),
                       np.ceil((max(ctn_bone) + 100)/100)*100]
    else:
        cp_ctn_bone = [np.round(min(ctn_tiss_bone) + 50), 2000]

        # Initialize array for the matching parameter values
    cp_par_lung, cp_par_fat, cp_par_soft, cp_par_bone = [], [], [], []

    # Calculate parameter value for connection points
    for i in cp_ctn_lung:
        cp_par_lung.append(np.polyval(p_lung_soft, i))
    for i in cp_ctn_fat:
        cp_par_fat.append(np.polyval(p_fat, i))
    for i in cp_ctn_soft:
        cp_par_soft.append(np.polyval(p_lung_soft, i))
    for i in cp_ctn_bone:
        cp_par_bone.append(np.polyval(p_bone, i))

    # Adjust lowest parameter value for lung to value of air, following NIST data
    # from https://physics.nist.gov/cgi-bin/Star/compos.pl?matno=104
    rho_air = 1.20479E-03  # mass density
    zi_air = np.array([6, 7, 8, 18])  # atomic number of components
    ai_air = np.array([12.011, 14.007, 15.999, 39.948])  # atomic mass of components
    wi_air = np.array([0.000124, 0.755267, 0.231781, 0.012827])  # weight fractions
    i_air = 85.7  # mean excitation energy
    rho_e_air = (rho_air * np.matmul(wi_air, (zi_air / ai_air)) / (rho_w * np.matmul(wi_w, zi_w / ai_w)))
    spr_air = rho_e_air * (datasheet['constants']['spr_num'] - np.log(i_air)) / datasheet['constants']['spr_den']

    # lowest value adjusted based on inputed ouput_parameter
    if datasheet['output_parameter'] == 'SPR':
        cp_par_lung[0], cp_par_lung[1] = spr_air, spr_air
    elif datasheet['output_parameter'] == 'MD':
        cp_par_lung[0], cp_par_lung[1] = rho_air, rho_air
    elif datasheet['output_parameter'] == 'RED':
        cp_par_lung[0], cp_par_lung[1] = rho_e_air, rho_e_air

    # Define relevant digits in parameter
    par_digits = 4  # number of digits to which to round the parameter
    offs = 1 * 10 ** (-par_digits)  # parameter offset in case connecting points have the same value

    # Check to see if slope of the segment connections are always positive

    # Check slope between air and lung
    if cp_par_lung[1] >= cp_par_lung[2]:
        cp_ctn_lung[2] = math.ceil((cp_par_lung[1] + offs - p_lung_soft[1]) / p_lung_soft[0])
        cp_par_lung[2] = np.polyval(p_lung_soft, cp_ctn_lung[2])

        note = "{} {} {} HU".format('--- The slope between air and lung tissue is negative or zero.',
                                    'The CT number for the lower end of the lung tissue curve is increased to',
                                    cp_ctn_lung[2])
        print(note)

    # Check slope between lung and adipose
    if np.polyval(p_lung_soft, cp_ctn_lung[-1]) >= np.polyval(p_fat, cp_ctn_fat[0]):
        print('--- The slope between lung and adipose is negative or zero. '
              'This should not happen. Please revise your input data.')

    # Check slope between Adipose and Soft Tissue
    if cp_par_fat[-1] >= cp_par_soft[0]:
        cp_ctn_fat[-1] = math.floor((cp_par_soft[0] - offs - p_fat[1]) / p_fat[0])
        cp_par_fat[-1] = np.polyval(p_fat, cp_ctn_fat[-1])

        note = "{} {} {} HU".format('--- The slope between adipose and soft tissue is negative or zero.',
                                    'The CT number for the upper end of the adipose curve is thus lowered to',
                                    cp_ctn_fat[-1])
        print(note)

    # Slope between Soft Tissue and Bone
    if cp_par_soft[-1] >= cp_par_bone[0]:
        cp_ctn_bone[0] = math.ceil((cp_par_soft[-1] + offs - p_bone[1]) / p_bone[0])
        cp_par_bone[0] = np.polyval(p_bone, cp_ctn_bone[0])

        note = "{} {} {} HU".format('--- The slope between soft tissue and bone is negative.',
                                    'The CT number for the lower end of the bone curve is increased to', cp_ctn_bone[0])
        print(note)

    # Create overall list containing all numbers
    cp_ctn = cp_ctn_lung + cp_ctn_fat + cp_ctn_soft + cp_ctn_bone
    cp_par = cp_par_lung + cp_par_fat + cp_par_soft + cp_par_bone

    return cp_ctn, cp_par


def hlut_export(datasheet, hluttype, recon_type):
    """
    Export of calculated SPR HLUTs in two different formats
    Input:  datasheet - Dictionary containing all calculated and measured data
            hluttype - HLUT to be exported
    Output: .txt and .csv files
    """

    # Export of .txt file
    for i in hluttype:
        filename = '{}_HLUT_{}'.format(datasheet['output_parameter'], i)
        with open('{}/{}.txt'.format(datasheet['output_folder'], filename), 'w') as f:
            ctn = datasheet['HLUTs'][i]['ctn']
            par = datasheet['HLUTs'][i][datasheet['output_parameter']]
            if recon_type == 'xray':
                if datasheet['output_parameter'] == 'MD':
                    f.write('CT number\t{} (g/cm3)\n'.format(datasheet['output_parameter']))
                else:
                    f.write('CT number\t{}\n'.format(datasheet['output_parameter']))
            elif recon_type == 'material':
                if datasheet['output_parameter'] == 'MD':
                    f.write('Scaled material parameter\t{} (g/cm3)\n'.format(datasheet['output_parameter']))
                else:
                    f.write('Scaled material parameter\t{}\n'.format(datasheet['output_parameter']))
            for line in range(0, len(ctn)):
                f.write(f'{round(ctn[line])}\t' + f'{np.round(par[line], decimals=4)}\n')

    # Export of .csv file
    # CT number in first line set to -1000 instead of -1024 for use in RayStation
    for i in hluttype:
        filename = '{}_HLUT_{}'.format(datasheet['output_parameter'], i)
        with open('{}/{}.csv'.format(datasheet['output_folder'], filename), 'w') as f:
            ctn = datasheet['HLUTs'][i]['ctn']
            par = datasheet['HLUTs'][i][datasheet['output_parameter']]
            f.write('-1000, ' + f'{np.round(par[0], decimals=4)} \n')
            for line in range(1, len(ctn)):
                f.write(f'{round(ctn[line])}, ' + f'{np.round(par[line], decimals=4)} \n')



def plot_hlut(datasheet, hluttype, recon_type):
    """
    Export of plots of the three different HLUTs
    Input:  datasheet - Dictionary containing all calculated and measured data
            hluttype - HLUT to be exported
    Output: Plots of the HLUTs as .pdf, .png and .svg
    """

    # Define colours for plot
    c_con, c_lung, c_fat, c_soft, c_bone = (
        'black', 'gold', 'darkorange', 'green', 'steelblue')

    ms = 5
    ls = 'dotted'

    # Custom legend handler for lung + soft tissues
    class HandlerLungSoft(HandlerBase):

        def create_artists(self, legend, orig_handle,
                           xdescent, ydescent, width, height,
                           fontsize, trans):

            y = height / 2
            segment_width = width / 4
            artists = []

            for j, color in enumerate([c_soft, c_lung, c_soft, c_lung]):
                x0 = xdescent + j * segment_width
                x1 = x0 + segment_width
                artists.append(
                    Line2D(
                        [x0, x1], [y, y],
                        color=color,
                        linewidth=2.5,
                        solid_capstyle='butt',
                        transform=trans))

            return artists

    # Custom legend handler for four coloured markers
    class HandlerMultipleMarkers(HandlerBase):

        def __init__(self, marker, colors):
            super().__init__()
            self.marker = marker
            self.colors = colors

        def create_artists(self, legend, orig_handle,
                           xdescent, ydescent, width, height,
                           fontsize, trans):

            artists = []
            y = height / 2

            positions = np.linspace(
                xdescent + width * 0.20,
                xdescent + width * 0.90,
                len(self.colors))

            for x_pos, color in zip(positions, self.colors):
                artists.append(
                    Line2D(
                        [x_pos], [y],
                        marker=self.marker,
                        color=color,
                        linestyle='None',
                        markersize=ms,
                        markeredgewidth=1.2,
                        transform=trans))

            return artists

    # Define legend handles
    tissue_colors = [c_lung, c_fat, c_soft, c_bone]

    lung_soft_handle = object()
    tabulated_handle = object()
    phantom_handle = object()

    legend_handles = [
        lung_soft_handle,
        Line2D([], [], color=c_fat, linewidth=2),
        Line2D([], [], color=c_bone, linewidth=2),
        Line2D([], [], color=c_con, ls=ls, linewidth=2),
        tabulated_handle]

    legend_labels = [
        'Lung + soft tissues',
        'Adipose tissues',
        'Bone tissues',
        'Connection lines',
        'Tab. human tissues'  ]

    if datasheet['output_parameter'] != 'MD':
        legend_handles.append(phantom_handle)
        legend_labels.append('Phantom inserts')

    handler_map = {
        lung_soft_handle: HandlerLungSoft(),
        tabulated_handle: HandlerMultipleMarkers('o', tissue_colors),
        phantom_handle: HandlerMultipleMarkers('x', tissue_colors) }

    # Generate plots
    for i in hluttype:

        fig, ax = plt.subplots(figsize=(10, 4))

        # Obtain HLUT data
        x = datasheet['HLUTs'][i]['ctn']
        y = datasheet['HLUTs'][i][datasheet['output_parameter']]

        # Specify output parameter
        if datasheet['output_parameter'] == 'SPR':
            y_axis = 'Stopping-power ratio'
            ins_y = datasheet['PhantomInserts']['SPR_calc']
            tht_y = datasheet['TabulatedHumanTissues']['SPR_calc']

        elif datasheet['output_parameter'] == 'RED':
            y_axis = 'Relative Electron Density'
            ins_y = datasheet['PhantomInserts']['rhoe_calc']
            tht_y = datasheet['TabulatedHumanTissues']['rhoe_calc']

        elif datasheet['output_parameter'] == 'MD':
            y_axis = 'Mass density (g/cm³)'
            ins_y = datasheet['PhantomInserts']['Density (g/cm3)']
            tht_y = datasheet['TabulatedHumanTissues']['Density (g/cm3)']

        # Specify HLUT type
        if i == 'head':
            ins_x = datasheet['CTnumbers']['CT number (Head)']
            tht_x = datasheet['TabulatedHumanTissues']['ctn_calc_head']
        elif i == 'body':
            ins_x = datasheet['CTnumbers']['CT number (Body)']
            tht_x = datasheet['TabulatedHumanTissues']['ctn_calc_body']       
        elif i == 'avgdCT':
            ins_x = datasheet['CTnumbers']['CT number (averaged)']
            tht_x = datasheet['TabulatedHumanTissues']['ctn_calc_avgCT']

        # Plot phantom insert datapoints
        if datasheet['output_parameter'] != 'MD':
            for j in range(len(datasheet['PhantomInserts']['Tissue group'])):
                tissue_group = datasheet['PhantomInserts']['Tissue group'][j]
                if tissue_group == 1:
                    plt.plot(ins_x[j], ins_y[j], 'x', color=c_lung, markersize=ms)
                elif tissue_group == 2:
                    plt.plot(ins_x[j], ins_y[j], 'x', color=c_fat, markersize=ms)
                elif tissue_group == 3:
                    plt.plot(ins_x[j], ins_y[j], 'x', color=c_soft, markersize=ms)
                elif tissue_group == 4:
                    plt.plot(ins_x[j], ins_y[j], 'x', color=c_bone, markersize=ms)

        # Plot tabulated human tissue datapoints
        for j in range(len(datasheet['TabulatedHumanTissues']['Tissue group'])):
            tissue_group = datasheet['TabulatedHumanTissues']['Tissue group'][j]
            if tissue_group == 1:
                plt.plot(tht_x[j], tht_y[j], 'o', color=c_lung, markersize=ms)
            elif tissue_group == 2:
                plt.plot(tht_x[j], tht_y[j], 'o', color=c_fat, markersize=ms)
            elif tissue_group == 3:
                plt.plot(tht_x[j], tht_y[j], 'o', color=c_soft, markersize=ms)

            elif tissue_group == 4:
                plt.plot(tht_x[j], tht_y[j], 'o', color=c_bone, markersize=ms)

        # Plot the HLUT
        plt.plot(x[0:2], y[0:2], color=c_con, ls=ls)
        plt.plot(x[1:3], y[1:3], color=c_con, ls=ls)

        plt.plot(x[2:4], y[2:4], color=c_soft)
        plt.plot(x[2:4], y[2:4], color=c_lung, ls=(2, (2, 2)))

        plt.plot(x[3:5], y[3:5], color=c_con, ls=ls)
        plt.plot(x[4:6], y[4:6], color=c_fat)
        plt.plot(x[5:7], y[5:7], color=c_con, ls=ls)

        plt.plot(x[6:8], y[6:8], color=c_soft)
        plt.plot(x[6:8], y[6:8], color=c_lung, ls=(2, (2, 2)))

        plt.plot(x[7:9], y[7:9], color=c_con, ls=ls)
        plt.plot(x[8:10], y[8:10], color=c_bone)
        plt.plot(x[9:11], y[9:11], color=c_bone)

        # Set title and axis labels
        if i == 'head' or i == 'body':
            ax.set_title('{} HLUT for the {} phantom'.format(
                datasheet['output_parameter'], i.capitalize()))
        elif i == 'avgdCT':
            ax.set_title('{} HLUT for average over Head and Body phantom'.format(
                datasheet['output_parameter']))
        
        if recon_type == 'xray':
            ax.set_xlabel('CT numbers (HU)')
        elif recon_type == 'material':
            ax.set_xlabel('Scaled material parameter (HU)')

        ax.set_ylabel(y_axis)

        # Determine maximum CT number
        max_x_ins = max(ins_x)
        max_x_tht = max(tht_x)
        max_x = max(max_x_ins, max_x_tht)
        x_max = np.ceil((max_x + 200) / 100) * 100

        ax.set_xlim([-1024, x_max])

        # Determine maximum y-axis value
        a = (y[-1] - y[-2]) / (x[-1] - x[-2])
        b = y[-1] - x[-1] * a
        max_y = a * x_max + b
        y_max = np.ceil(max_y * 10) / 10

        ax.set_ylim([0, y_max])

        # Main plot grid
        ax.yaxis.grid(
            which='major',
            color='gray',
            linestyle='-',
            alpha=0.3)

        # Plot legend
        ax.legend(
            legend_handles,
            legend_labels,
            handler_map=handler_map,
            frameon=True,
            handlelength=3.0,
            handletextpad=0.6,
            labelspacing=0.4,
            borderpad=0.5)

        # Create inset
        axins = ax.inset_axes([0.55, 0.1, 0.4, 0.4])

        # Plot phantom insert datapoints in inset
        if datasheet['output_parameter'] != 'MD':

            for j in range(len(datasheet['PhantomInserts']['Tissue group'])):
                tissue_group = datasheet['PhantomInserts']['Tissue group'][j]
                if tissue_group == 1:
                    axins.plot(ins_x[j], ins_y[j], 'x', color=c_lung)
                elif tissue_group == 2:
                    axins.plot(ins_x[j], ins_y[j], 'x', color=c_fat)
                elif tissue_group == 3:
                    axins.plot(ins_x[j], ins_y[j], 'x', color=c_soft)
                elif tissue_group == 4:
                    axins.plot(ins_x[j], ins_y[j], 'x', color=c_bone)

        # Plot tabulated human tissue datapoints in inset
        for j in range(len(datasheet['TabulatedHumanTissues']['Tissue group'])):
            tissue_group = datasheet['TabulatedHumanTissues']['Tissue group'][j]
            if tissue_group == 1:
                axins.plot(tht_x[j], tht_y[j], 'o', color=c_lung)
            elif tissue_group == 2:
                axins.plot(tht_x[j], tht_y[j], 'o', color=c_fat)
            elif tissue_group == 3:
                axins.plot(tht_x[j], tht_y[j], 'o', color=c_soft)
            elif tissue_group == 4:
                axins.plot(tht_x[j], tht_y[j], 'o', color=c_bone)

        # Plot HLUT in inset
        axins.plot(x[2:4], y[2:4], color=c_soft)
        axins.plot(x[2:4], y[2:4], color=c_lung, ls=(2, (2, 2)))

        axins.plot(x[3:5], y[3:5], color=c_con, ls=ls)
        axins.plot(x[4:6], y[4:6], color=c_fat)
        axins.plot(x[5:7], y[5:7], color=c_con, ls=ls)

        axins.plot(x[6:8], y[6:8], color=c_soft)
        axins.plot(x[6:8], y[6:8], color=c_lung, ls=(2, (2, 2)))

        axins.plot(x[7:9], y[7:9], color=c_con, ls=ls)
        axins.plot(x[8:10], y[8:10], color=c_bone)

        # Inset limits and appearance
        axins.set_xlim(-170, 170)
        axins.set_ylim(0.8, 1.2)
        axins.set_title('Adipose and soft tissue region')
        axins.yaxis.grid(
            which='major',
            color='gray',
            linestyle='-',
            alpha=0.3)
        axins.xaxis.grid(False)


        # Save figures
        plt.savefig(
            '{}/for_report/svg/hlut_{}.svg'.format(
                datasheet['output_folder'], i))

        plt.savefig(
            '{}/for_report/svg/hlut_{}.pdf'.format(
                datasheet['output_folder'], i),
            bbox_inches='tight', dpi=300)
        
        plt.savefig(
            '{}/for_report/svg/hlut_{}.png'.format(
                datasheet['output_folder'], i),
            bbox_inches='tight', dpi=300)

        plt.close(fig)