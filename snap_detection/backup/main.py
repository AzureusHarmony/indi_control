from window_launcher import windowLauncher
from record import Record
from snap import is_Snap, Load
from draw import PRTS

import time

class Azureus:
    def __init__(self, template_num):
        self.status = 0
        self.template_num = template_num - 1


    def roll(self):
        self.status = self.status % self.template_num
        self.status += 1

    def set_status(self, status):
        if status <= self.template_num - 1:
            self.status = status
        else:
            self.status = 0
            print("Status out of range, reset to 0")

if __name__ == "__main__":
    PRTS_D = PRTS(index=2)
    wl = windowLauncher()
    azureus = Azureus(wl.get_template_num())
    Load('pth1/best_pth')
    print("Counting!")

    buffer = []
    count = 0
    activateFlag = False

    while True:
        Record("tmp/tmp.wav")
        tmp = is_Snap("tmp/tmp.wav")

        if tmp > 0.7 and not activateFlag:
            activateFlag = True
            PRTS_D.display(duration=10)
        elif tmp > 0.7 and activateFlag:
            PRTS_D.stasis()

        if activateFlag:
            buffer.append(tmp)


        if len(buffer) >= 3:
            for val in buffer:
                if val > 0.7:
                    count += 1
            activateFlag = False

            if count == 1:
                print("==============")
                print("Snap detected!")

                

                azureus.roll()
                print(azureus.status)
                wl.RunTemplate(template_index=azureus.status, debug=False)


                count = 0
                buffer = []

                PRTS_D.stop()


            elif count >= 2:
                print("==============")
                print("multisnap detected!")

                azureus.set_status(0)
                print(azureus.status)
                wl.RunTemplate(template_index=azureus.status, debug=False)

                time.sleep(5)

                count = 0
                buffer = []
                PRTS_D.stop()

            else:
                count = 0
                buffer = []
                PRTS_D.stop()



