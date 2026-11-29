import unittest, math, types, xml.etree.ElementTree as ET
import prism_project as p
import prism_plot as c
class ScriptFirstTests(unittest.TestCase):
 def test_axis(self):
  self.assertEqual(p.axis_commands(types.SimpleNamespace(x_min=0,x_max=2,y_interval=10)),['SetAxisLimits X bottom 0','SetAxisLimits X top 2','SetAxisLimits Y Interval 10'])
  for args in [dict(y_interval=0),dict(x_min=2,x_max=1),dict(y_max=math.inf)]:
   with self.assertRaises(ValueError):p.axis_commands(types.SimpleNamespace(**args))
 def test_title_and_old_rows(self):
  col=ET.Element(c.tag('YColumn'));title=ET.SubElement(col,c.tag('Title'));ET.SubElement(title,c.tag('i')).text='Gene'
  sub=ET.SubElement(col,c.tag('Subcolumn'))
  for v in ['1','2','3']:ET.SubElement(sub,c.tag('d')).text=v
  original=ET.tostring(title)
  c.replace_values(col,['7'],'Gene')
  self.assertEqual(ET.tostring(title),original)
  self.assertEqual([d.text for d in sub],['7'])
  c.replace_values(col,['8'],'Other');self.assertEqual(title.text,'Other');self.assertEqual(len(title),0)
 def test_receipt(self):
  r=c.output_summary({'status':'failed','error':'native failed','execution':{'cleanup':{'status':'cleanup_pending'}},'large':'x'*999},'manifest.json')
  self.assertEqual(r['error'],'native failed');self.assertEqual(r['cleanup']['status'],'cleanup_pending');self.assertNotIn('large',r)
if __name__=='__main__':unittest.main()
