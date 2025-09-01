import os
import sys
import subprocess
import numpy as np

def command_line_args():
    parser = argparse.ArgumentParser(
            description="A tool to run ipMosflm indexing and strategy given two diffraction images")
    parser.add_argument('-i', '--image1', default=None, help='Path to the input image #1')
    parser.add_argument('-j', '--image2', default=None, help='Path to the input image #2')
    parser.add_argument('-w', '--workspace', default=os.path.abspath(os.curdir),
                        help='Workspace directory or path. Default is the folder from which script is executed.')
    parser.add_argument("-v", "--verbose", default=False, action="store_true",
                        help="Activates option to print strategy statistics, default is silent mode")
    parser.add_argument("-a", "--anomalous", default=False, action="store_true",
                        help="Toggle anomalous strategy (maximizes number of anomalous pairs)")
    parser.add_argument('-r', '--resolution', type=float, default=None, help='Set custom resolution limit.')

    args = parser.parse_args()
    return args

class MosflmStrategy(object):

    def __init__(self, args):
        self.args = args
        self.image1 = args.image1
        self.image2 = args.image2
        self.workdir = args.workspace
        self.prefix = os.path.basename(self.image1).rsplit('.',1)[0].rsplit('_', 1)[0]
        self.verbose = args.verbose
        self.resolution = args.resolution if args.resolution is not None else 999
        self.anomalous = args.anomalous
        self.sg = "P1"
        self.uc = "100, 100, 100, 90, 90, 90"
        self.completeness = 0
        self.start_phi = 0
        self.end_phi = 0

    def get_phi_angles(self):
        return self.start_phi, self.end_phi

    def get_completeness(self):
        return self.completeness

    def get_crystal_params(self):
        return self.sg, self.uc

    def get_resolution(self):
        return self.resolution

    def read_header(self, image):
        with open(image, 'rb') as imgf:
            header = imgf.readlines()[:50]

        # extract start PHI
        phi_line = [str(l) for l in header if 'start_angle' in str(l).lower()]
        start_phi = float(self._find_by_unit(phi_line, 'deg')[0])

        # calculate end PHI
        phi_line = [str(l) for l in header if 'angle_increment' in str(l).lower()]
        end_phi = start_phi + float(self._find_by_unit(phi_line, 'deg')[0])

        print(f"PHI RANGE {start_phi} - {end_phi} for {image}")

        # determine detector (Eiger or Pilatus)
        det_line = [str(l) for l in header if 'detector' in str(l).lower()][0]
        if 'eiger' in det_line.lower():
            detector = 'Eiger'
        elif 'pilatus' in det_line.lower():
            detector = "Pilatus"
        else:
            detector = "Unknown"

        return start_phi, end_phi, detector

    def write_index_command(self):
        start_phi_1, end_phi_1, detector = self.read_header(self.image1)
        start_phi_2, end_phi_2, detector = self.read_header(self.image2)

        mosflm_cmd = f"""
        GENFILE {self.prefix}.gen
        NEWMAT {self.prefix}.mat
        directory {self.workdir}
        template {self.prefix}_#####.cbf
        image 1
        head
        go

        image 2
        head brief
        go

        limits remove all

        nullpix -1
        findspots rmin -2.0 rmax -147.7725 yoffset 3.8 BOX 16 16 ICE sumimages 1
        findspots find 1 phi {start_phi_1} {end_phi_1} file "{self.prefix}_00001.spt"
        go

        findspots find 2 phi {start_phi_2} {end_phi_2} file "{self.prefix}_00002.spt"
        go

        autoindex dps images 1 2 files "{self.prefix}_00001.spt" "{self.prefix}_00002.spt"
        go

        """
        return mosflm_cmd

    def write_strategy_command(self):
        anom = "anomalous" if self.anomalous is True else "notanom"
        mosflm_cmd = f"""
        GENFILE {self.prefix}.gen
        directory {self.workdir}
        template {self.prefix}_#####.cbf
        image 1
        head
        go

        cell {self.uc}
        symmetry {self.sg}
        resolution {self.resolution} low 50.0

        matrix {self.prefix}.mat

        strategy auto {anom}
        go

        stats
                """
        return mosflm_cmd

    def write_mosflm_script(self, mosflm_cmd, filename="mosflm.scr"):
        filename = os.path.join(self.workdir, filename)
        with open(filename, 'w') as f:
            f.write(mosflm_cmd)

    def execute_mosflm_script(self, mosflm_cmd, filename):
        self.write_mosflm_script(mosflm_cmd, filename)
        cmd = f"bash -c \' ipmosflm < {filename} | tee {filename}.log '"
        result = subprocess.run(cmd, capture_output=True, shell=True, text=True)
        stdout_lines = result.stdout.split('\n')
        return stdout_lines

    def index(self):
        idx_stdout = self.execute_mosflm_script(
            mosflm_cmd=self.write_index_command(),
            filename="idx.scr",
        )

        # extract resolution limit
        # This would be highest resolution reported from spotfinding
        res_lines = [r for r in idx_stdout if 'highest resolution' in r.lower()]
        res_figures = [float(f) for f in self._find_by_unit(res_lines, 'angstrom')]
        self.resolution = np.min(res_figures)
        if self.verbose:
            print (f"ESTIMATED RESOLUTION: {self.resolution}")
            if self.args.resolution is not None:
                print(f"SETTING TO USER-PROVIDED RESOLUTION: {self.args.resolution}")
                self.resolution = self.args.resolution

        # print recommended indexing result
        # TODO: INSERT RUCHI'S SCRIPT HERE / MAKE IT AN OPTION
        sg_line = [i for i in idx_stdout if 'suggested solution' in i.lower()][0]
        self.sg = [i for i in sg_line.split(' ') if i != ''][-1]
        uc_line = [i for i in idx_stdout if 'final cell (after refinement)' in i.lower()][0]
        uc_extract = [i for i in uc_line.split(' ') if i != ''][5:]
        self.uc = ' '.join(uc_extract)
        if self.verbose:
            print (f"SG = {self.sg}, UC = {self.uc}")

    def strategy(self):
        stg_stdout = self.execute_mosflm_script(
            mosflm_cmd=self.write_strategy_command(),
            filename="strategy.scr",
        )

        # extract completeness estimate and PHI angles
        stg_block = self._find_block_by_start(
                    txt_lines = stg_stdout,
                    start_line = "Checking completeness of data",
                    n_lines = 6,
                )
        stg_line = ' '.join([l for l in stg_block if l != '\n'])
        comp, start_phi, end_phi = self._find_by_position(stg_line, pos=[7,19,21])
        self.completeness = float(comp[:-1])
        self.start_phi = float(start_phi)
        self.end_phi = float(end_phi)

        if self.verbose:
            print (f"PROJECTED COMPLETENESS = {self.completeness}%")
            print (f"SUGGESTED WEDGE = {self.start_phi} - {self.end_phi}")

            print("\nSTATS PER RESOLUTION BIN:")
            start_line = "unique reflections   predicted reflections   percentage predicted"
            for ln in self._find_block_by_start(
                txt_lines = stg_stdout,
                start_line = start_line,
                n_lines = 10,
                ):
                    print(ln)

            if self.anomalous:
                anom_start_line = "ANOMALOUS DATA"
                for ln in self._find_block_by_start(
                    txt_lines = stg_stdout,
                    start_line=anom_start_line,
                    n_lines=19,
                ):
                    print(ln)

    @staticmethod
    def _find_lines(txt_lines, search_lines):
        found_lines = []
        for sln in search_lines:
            ln = [str(l) for l in txt_lines if sln in str(l).lower()][0]
            found_lines.append(ln)
        return found_lines

    @staticmethod
    def _find_block_by_start(txt_lines, start_line, n_lines):
        block_lines = []
        counter = n_lines
        counter_on = False
        for ln in txt_lines:
            if counter_on:
                if counter == 0:
                    break
                else:
                    block_lines.append(ln)
                    counter -= 1
            if start_line in ln:
                counter_on = True
                block_lines.append(ln)
        return block_lines

    @staticmethod
    def _find_by_position(txt_line, pos=0):
        items = []
        parts = [p for p in txt_line.split(' ') if p != '']
        if type(pos) not in (list, tuple):
            pos = [pos]
        for p in pos:
            items.append(parts[p])
        return items

    @staticmethod
    def _find_by_unit(txt_lines, unit):
        figures = []
        for ln in txt_lines:
            parts = [p for p in ln.split(' ') if p != '']
            for item in parts:
                idx = parts.index(item)
                if unit in parts[idx+1].lower():
                    figures.append(item)
                    break
        return figures

    def run(self):
        self.index()
        self.strategy()


if __name__ == '__main__':
    print("Running strategy...")
    args = command_line_args()
    strategy = MosflmStrategy(args=args)
    strategy.run()

# ---> end
