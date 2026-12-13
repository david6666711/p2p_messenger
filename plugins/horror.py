NAME = 'Slow dread / хоррор'
def apply(clip):
    return {'effect':'Horror', 'fade':True, 'keyframes':[{'time':0,'zoom':1},{'time':clip['duration'],'zoom':1.28}]}
