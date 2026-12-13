NAME = 'Neon pulse / неоновый импульс'
def apply(clip):
    d=clip['duration']
    return {'effect':'Cyberpunk', 'keyframes':[{'time':0,'zoom':1},{'time':d*.35,'zoom':1.32},{'time':d*.7,'zoom':1.05},{'time':d,'zoom':1.18}]}
