; ModuleID = 'p1prog.cpp'
source_filename = "p1prog.cpp"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

$__clang_call_terminate = comdat any

; Function Attrs: mustprogress uwtable
define dso_local i32 @garde(i32 noundef %m, i32 noundef %n) local_unnamed_addr #0 {
entry:
  %call = tail call i32 @verifier(i32 noundef %m)
  %tobool.not = icmp eq i32 %call, 0
  br i1 %tobool.not, label %cleanup, label %for.cond.preheader

for.cond.preheader:                               ; preds = %entry
  %cmp11 = icmp sgt i32 %n, 0
  br i1 %cmp11, label %for.body, label %cleanup

for.body:                                         ; preds = %for.cond.preheader, %for.inc
  %i.013 = phi i32 [ %inc, %for.inc ], [ 0, %for.cond.preheader ]
  %t.012 = phi i32 [ %t.1, %for.inc ], [ 0, %for.cond.preheader ]
  %rem = urem i32 %i.013, 3
  %cmp1 = icmp eq i32 %rem, 0
  br i1 %cmp1, label %for.inc, label %if.end3

if.end3:                                          ; preds = %for.body
  %add = add nsw i32 %i.013, %m
  %call4 = tail call i32 @effet(i32 noundef %add)
  %add5 = add nsw i32 %call4, %t.012
  br label %for.inc

for.inc:                                          ; preds = %for.body, %if.end3
  %t.1 = phi i32 [ %t.012, %for.body ], [ %add5, %if.end3 ]
  %inc = add nuw nsw i32 %i.013, 1
  %exitcond.not = icmp eq i32 %inc, %n
  br i1 %exitcond.not, label %cleanup, label %for.body, !llvm.loop !5

cleanup:                                          ; preds = %for.inc, %for.cond.preheader, %entry
  %retval.0 = phi i32 [ -1, %entry ], [ 0, %for.cond.preheader ], [ %t.1, %for.inc ]
  ret i32 %retval.0
}

declare i32 @verifier(i32 noundef) local_unnamed_addr #1

declare i32 @effet(i32 noundef) local_unnamed_addr #1

; Function Attrs: mustprogress uwtable
define dso_local i32 @contourne(i32 noundef %m) local_unnamed_addr #0 {
entry:
  %cmp = icmp sgt i32 %m, 10
  br i1 %cmp, label %if.then, label %return.sink.split

if.then:                                          ; preds = %entry
  %call = tail call i32 @verifier(i32 noundef %m)
  %tobool.not = icmp eq i32 %call, 0
  br i1 %tobool.not, label %return, label %return.sink.split

return.sink.split:                                ; preds = %entry, %if.then
  %call3 = tail call i32 @effet(i32 noundef %m)
  br label %return

return:                                           ; preds = %return.sink.split, %if.then
  %retval.0 = phi i32 [ 0, %if.then ], [ %call3, %return.sink.split ]
  ret i32 %retval.0
}

; Function Attrs: mustprogress uwtable
define dso_local i32 @cas_multiples(i32 noundef %m) local_unnamed_addr #0 {
entry:
  switch i32 %m, label %return [
    i32 1, label %sw.bb
    i32 5, label %sw.bb1
    i32 90, label %sw.bb3
  ]

sw.bb:                                            ; preds = %entry
  %call = tail call i32 @effet(i32 noundef 1)
  br label %return

sw.bb1:                                           ; preds = %entry
  %call2 = tail call i32 @autre(i32 noundef 2)
  br label %return

sw.bb3:                                           ; preds = %entry
  %call4 = tail call i32 @verifier(i32 noundef 3)
  %call5 = tail call i32 @effet(i32 noundef 90)
  br label %return

return:                                           ; preds = %entry, %sw.bb3, %sw.bb1, %sw.bb
  %retval.0 = phi i32 [ %call5, %sw.bb3 ], [ %call2, %sw.bb1 ], [ %call, %sw.bb ], [ 0, %entry ]
  ret i32 %retval.0
}

declare i32 @autre(i32 noundef) local_unnamed_addr #1

; Function Attrs: mustprogress uwtable
define dso_local i32 @cas_gardes(i32 noundef %m) local_unnamed_addr #0 {
entry:
  %call = tail call i32 @verifier(i32 noundef %m)
  %tobool.not = icmp eq i32 %call, 0
  br i1 %tobool.not, label %return, label %if.end

if.end:                                           ; preds = %entry
  switch i32 %m, label %return [
    i32 1, label %sw.bb
    i32 5, label %sw.bb2
  ]

sw.bb:                                            ; preds = %if.end
  %call1 = tail call i32 @effet(i32 noundef 1)
  br label %return

sw.bb2:                                           ; preds = %if.end
  %call3 = tail call i32 @autre(i32 noundef 2)
  %call4 = tail call i32 @effet(i32 noundef 4)
  %add = add nsw i32 %call4, %call3
  br label %return

return:                                           ; preds = %if.end, %entry, %sw.bb2, %sw.bb
  %retval.0 = phi i32 [ %add, %sw.bb2 ], [ %call1, %sw.bb ], [ 0, %entry ], [ 0, %if.end ]
  ret i32 %retval.0
}

; Function Attrs: mustprogress uwtable
define dso_local i32 @irreductible(i32 noundef %m, i32 noundef %n) local_unnamed_addr #0 {
entry:
  %tobool.not = icmp eq i32 %m, 0
  br i1 %tobool.not, label %a, label %b

a:                                                ; preds = %entry, %b
  %n.addr.0 = phi i32 [ %inc, %b ], [ %n, %entry ]
  %call = tail call i32 @autre(i32 noundef %n.addr.0)
  %cmp = icmp sgt i32 %n.addr.0, 3
  br i1 %cmp, label %if.then1, label %b

if.then1:                                         ; preds = %a
  %call2 = tail call i32 @effet(i32 noundef %n.addr.0)
  ret i32 %call2

b:                                                ; preds = %a, %entry
  %n.addr.1 = phi i32 [ %n, %entry ], [ %n.addr.0, %a ]
  %call4 = tail call i32 @verifier(i32 noundef %m)
  %inc = add nsw i32 %n.addr.1, 1
  br label %a
}

; Function Attrs: mustprogress uwtable
define dso_local i32 @exceptions(i32 noundef %m) local_unnamed_addr #0 personality ptr @__gxx_personality_v0 {
entry:
  %call = invoke i32 @verifier(i32 noundef %m)
          to label %return unwind label %lpad

lpad:                                             ; preds = %entry
  %0 = landingpad { ptr, i32 }
          catch ptr null
  %1 = extractvalue { ptr, i32 } %0, 0
  %2 = tail call ptr @__cxa_begin_catch(ptr %1) #3
  %call3 = invoke i32 @effet(i32 noundef %m)
          to label %invoke.cont2 unwind label %lpad1

invoke.cont2:                                     ; preds = %lpad
  tail call void @__cxa_end_catch()
  br label %return

lpad1:                                            ; preds = %lpad
  %3 = landingpad { ptr, i32 }
          cleanup
  invoke void @__cxa_end_catch()
          to label %eh.resume unwind label %terminate.lpad

return:                                           ; preds = %entry, %invoke.cont2
  %retval.0 = phi i32 [ %call3, %invoke.cont2 ], [ %call, %entry ]
  ret i32 %retval.0

eh.resume:                                        ; preds = %lpad1
  resume { ptr, i32 } %3

terminate.lpad:                                   ; preds = %lpad1
  %4 = landingpad { ptr, i32 }
          catch ptr null
  %5 = extractvalue { ptr, i32 } %4, 0
  tail call void @__clang_call_terminate(ptr %5) #4
  unreachable
}

declare i32 @__gxx_personality_v0(...)

declare ptr @__cxa_begin_catch(ptr) local_unnamed_addr

declare void @__cxa_end_catch() local_unnamed_addr

; Function Attrs: noinline noreturn nounwind uwtable
define linkonce_odr hidden void @__clang_call_terminate(ptr noundef %0) local_unnamed_addr #2 comdat {
  %2 = tail call ptr @__cxa_begin_catch(ptr %0) #3
  tail call void @_ZSt9terminatev() #4
  unreachable
}

declare void @_ZSt9terminatev() local_unnamed_addr

; Function Attrs: mustprogress uwtable
define dso_local i32 @imbrique(i32 noundef %n) local_unnamed_addr #0 {
entry:
  %cmp26 = icmp sgt i32 %n, 0
  br i1 %cmp26, label %for.cond1.preheader, label %for.cond.cleanup

for.cond1.preheader:                              ; preds = %entry, %cleanup
  %i.028 = phi i32 [ %inc11, %cleanup ], [ 0, %entry ]
  %s.027 = phi i32 [ %s.1.lcssa, %cleanup ], [ 0, %entry ]
  %cmp222.not = icmp eq i32 %i.028, 0
  br i1 %cmp222.not, label %cleanup, label %for.body4

for.cond.cleanup:                                 ; preds = %cleanup, %entry
  %s.0.lcssa = phi i32 [ 0, %entry ], [ %s.1.lcssa, %cleanup ]
  ret i32 %s.0.lcssa

for.body4:                                        ; preds = %for.cond1.preheader, %for.inc
  %j.024 = phi i32 [ %inc, %for.inc ], [ 0, %for.cond1.preheader ]
  %s.123 = phi i32 [ %s.2, %for.inc ], [ %s.027, %for.cond1.preheader ]
  %call = tail call i32 @autre(i32 noundef %j.024)
  %tobool.not = icmp eq i32 %call, 0
  br i1 %tobool.not, label %if.end, label %cleanup

if.end:                                           ; preds = %for.body4
  %call5 = tail call i32 @verifier(i32 noundef %j.024)
  %tobool6.not = icmp eq i32 %call5, 0
  br i1 %tobool6.not, label %for.inc, label %if.then7

if.then7:                                         ; preds = %if.end
  %call8 = tail call i32 @effet(i32 noundef %j.024)
  %add = add nsw i32 %call8, %s.123
  br label %for.inc

for.inc:                                          ; preds = %if.end, %if.then7
  %s.2 = phi i32 [ %add, %if.then7 ], [ %s.123, %if.end ]
  %inc = add nuw nsw i32 %j.024, 1
  %exitcond.not = icmp eq i32 %inc, %i.028
  br i1 %exitcond.not, label %cleanup, label %for.body4, !llvm.loop !8

cleanup:                                          ; preds = %for.inc, %for.body4, %for.cond1.preheader
  %s.1.lcssa = phi i32 [ %s.027, %for.cond1.preheader ], [ %s.2, %for.inc ], [ %s.123, %for.body4 ]
  %inc11 = add nuw nsw i32 %i.028, 1
  %exitcond30.not = icmp eq i32 %inc11, %n
  br i1 %exitcond30.not, label %for.cond.cleanup, label %for.cond1.preheader, !llvm.loop !9
}

attributes #0 = { mustprogress uwtable "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #2 = { noinline noreturn nounwind uwtable "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { nounwind }
attributes #4 = { noreturn nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 1, !"wchar_size", i32 4}
!1 = !{i32 8, !"PIC Level", i32 2}
!2 = !{i32 7, !"PIE Level", i32 2}
!3 = !{i32 7, !"uwtable", i32 2}
!4 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!5 = distinct !{!5, !6, !7}
!6 = !{!"llvm.loop.mustprogress"}
!7 = !{!"llvm.loop.unroll.disable"}
!8 = distinct !{!8, !6, !7}
!9 = distinct !{!9, !6, !7}
