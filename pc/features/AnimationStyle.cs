using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;

// Animation style: how long a change of state or place takes. Every style stays
// inside pc/DESIGN.md: eased out, no bounce, at most 200 ms, and instant when
// Windows animation effects are off or when None is chosen.
static class MotionStyle {
    public const int Standard=0, Gentle=1, Quick=2, None=3;
    public static int Style=Standard;
    public static bool Allowed{get{return Style!=None && SystemParameters.ClientAreaAnimation;}}
    public static TimeSpan Motion{
        get{
            if(!Allowed)return TimeSpan.Zero;
            return Style==Gentle?Theme.GentleMotion:Style==Quick?Theme.QuickMotion:Theme.Motion;
        }
    }
    public static TimeSpan Slide{
        get{
            if(!Allowed)return TimeSpan.Zero;
            return Style==Gentle?Theme.GentleSlide:Style==Quick?Theme.QuickSlide:Theme.Slide;
        }
    }
}

partial class Desktop {
    public partial class Profile { public int AnimationStyle; }

    static readonly string[] AnimationNames={"Standard","Gentle","Quick","None, changes are instant"};
    ComboBox animationChoice;

    void Init_AnimationStyle(){
        MotionStyle.Style=cfg.AnimationStyle>=0 && cfg.AnimationStyle<=3?cfg.AnimationStyle:MotionStyle.Standard;
        AddSettingsSection("Animation style",470,delegate{
            animationChoice=Ui.Choice("Animation style",AnimationNames);
            var panel=new StackPanel();panel.Children.Add(animationChoice);
            panel.Children.Add(Ui.Note("Motion only follows a change of state, eases out and never bounces. Windows animation settings still turn it off."));
            return panel;
        },
        delegate(Profile p){animationChoice.SelectedIndex=p.AnimationStyle>=0 && p.AnimationStyle<=3?p.AnimationStyle:0;},
        delegate(Profile p){p.AnimationStyle=animationChoice.SelectedIndex>=0?animationChoice.SelectedIndex:0;},
        null);
        SettingsSaved+=delegate{ApplyAnimationStyle();};
    }

    void ApplyAnimationStyle(){
        MotionStyle.Style=cfg.AnimationStyle>=0 && cfg.AnimationStyle<=3?cfg.AnimationStyle:MotionStyle.Standard;
    }

    async Task Check_AnimationStyle(){
        int saved=cfg.AnimationStyle;
        try{
            cfg.AnimationStyle=MotionStyle.None;ApplyAnimationStyle();
            if(MotionStyle.Allowed || MotionStyle.Motion!=TimeSpan.Zero || MotionStyle.Slide!=TimeSpan.Zero)
                throw new Exception("The instant animation style still animates");
            cfg.AnimationStyle=MotionStyle.Quick;ApplyAnimationStyle();
            if(MotionStyle.Motion>Theme.MotionLimit || MotionStyle.Slide>Theme.MotionLimit)
                throw new Exception("Quick animation is longer than 200 ms");
            cfg.AnimationStyle=MotionStyle.Gentle;ApplyAnimationStyle();
            if(MotionStyle.Motion>Theme.MotionLimit || MotionStyle.Slide>Theme.MotionLimit)
                throw new Exception("Gentle animation is longer than 200 ms");
            if(MotionStyle.Motion>MotionStyle.Slide)
                throw new Exception("Words animate slower than the pill");
            cfg.AnimationStyle=MotionStyle.Standard;ApplyAnimationStyle();
        }finally{cfg.AnimationStyle=saved;ApplyAnimationStyle();}
        await Task.Yield();
    }
}
