import pytest

from decompnet.app import agent_tokens, repair_ranking, tools
from decompnet.repairs import _registry
from decomprepair import captured_repairs

# The target's set-up of `send`: $a0 and $a1 only, so a later argument the draft passes is one too many.
TWO_ARGUMENTS = 'addiu $a1, $zero, 0\njal send\naddiu $a0, $zero, 0\njr $ra\nnop\n'


def call_arity(source, name, asm):
    """The library's arity repair that reads the listing (a module of the library only, so asked by name)."""
    return _registry.run_json('captured_call_arity', {'source': source, 'name': name, 'asm': asm, 'arch': 'mips'})


def test_coordinated_arity_changes_call_and_prototype():
    source='void send(int,int,int,char); void f(Obj *p){send(0,0,p->x,p->y);}'
    out=call_arity(source,'f',TWO_ARGUMENTS)
    assert [family for family,_ in out]==['call_arity']   # (send(0) would lose the $a1 the target sets)
    assert 'void send(int, int);' in out[0][1] and 'send(0, 0)' in out[0][1]
    assert not call_arity(source.replace('p->y','read()'),'f',TWO_ARGUMENTS)
    assert not call_arity(source.replace('send(0,0,p->x,p->y);','send(0,0,p->x,p->y);send(0,0,p->x,p->y);'),'f',TWO_ARGUMENTS)
    # a third register the target sets for the call is an argument: nothing is dropped
    assert not call_arity(source,'f','addiu $a2, $zero, 1\n'+TWO_ARGUMENTS)
    assert not any(f=='call_arity' for f,_ in captured_repairs.variants(source,'f'))   # it has no listing to ask


def test_struct_byte_offsets_are_coordinated_and_bounded():
    source='typedef struct {int a,b;} S; extern S *global; void f(){S *local; use(local+12);use(global+20);}'
    out=[s for f,s in captured_repairs.variants(source,'f') if f=='struct_byte_offset']
    assert len(out)==2
    assert '(unsigned char *)local + 12' in out[0] and '(unsigned char *)global + 20' in out[0]
    assert not captured_repairs.variants(source.replace('local+12','local+i').replace('global+20','global++'),'f')


def test_switch_call_distribution_rejects_side_effects_and_fallthrough():
    source='void f(int n){int x;switch(n){case 1:x=10;break;default:x=20;break;}result=send(x,4);finish();}'
    out=[s for f,s in captured_repairs.variants(source,'f') if f=='switch_call']
    assert len(out)==1 and 'send(10, 4)' in out[0] and 'send(20, 4)' in out[0]
    assert out[0].count('result=send')==2
    assert not any(f=='switch_call' for f,_ in captured_repairs.variants(source.replace('x=10','x=read()'),'f'))
    assert not any(f=='switch_call' for f,_ in captured_repairs.variants(source.replace('x=10;break;','x=10;'),'f'))
    assert not any(f=='switch_call' for f,_ in captured_repairs.variants(source.replace('finish();','finish(x);'),'f'))


def test_ineffective_families_shared_by_workers_and_distinct_trials(tmp_path):
    from decompnet.app.engine import RomNetwork
    from tests.test_claims import _game

    net, _ = _game(tmp_path, [('f', 10, 'open')])
    fn = net._function('f', 'game')
    base = {'score': 1, 'source': 'parent', 'rows': [('r', 'a', 'b')]}
    scope = repair_ranking.effect_scope(net, fn, base['source'])
    families = ['slow', 'new']
    repair_ranking.remember(net, fn, scope, base, [('slow', 'first', base), ('slow', 'first', base),
                                                   ('slow', 'cached', base | {'cached': True})])
    assert repair_ranking.demote(net, fn, scope, families) == families
    peer = RomNetwork(tmp_path / 'app.db', tmp_path)
    repair_ranking.remember(peer, fn, scope, base, [('slow', 'second', base)])
    assert repair_ranking.demote(net, fn, scope, families) == ['new', 'slow']
    new_parent = repair_ranking.effect_scope(net, fn, 'new parent')
    assert repair_ranking.demote(peer, fn, new_parent, families) == families
    with net.store.tx() as db:
        db.execute("UPDATE functions SET target=X'01020304' WHERE id=?", (fn['id'],))
    new_build = repair_ranking.effect_scope(net, net._function('f', 'game'), base['source'])
    assert repair_ranking.demote(peer, fn, new_build, families) == families
    repair_ranking.remember(peer, fn, scope, base, [('slow', 'third', base | {'rows': [('r', 'a', 'c')]})])
    assert repair_ranking.demote(net, fn, scope, families) == families


def test_compiler_trial_schema_excludes_family_payloads():
    from pydantic import ValidationError
    assert tools.CompilerTrial(compiler='current').compiler=='current'
    with pytest.raises(ValidationError):tools.CompilerTrial(family='signedness')


def test_matched_alias_and_full_alias(tmp_path):
    from tests.test_claims import _game
    net,_=_game(tmp_path,[('f',10,'open')]);agent,_=net.local_agent('a')
    assert 'No verified' in agent_tokens.function_view(net,agent,'game','f','matched')


def test_redraft_prose_is_actionable_without_calling_backend():
    from decompnet.network import NetworkError
    with pytest.raises(NetworkError,match='C declarations'):
        tools._redraft(None,'game','f','Load the arguments after the prologue')
    with pytest.raises(NetworkError,match='C declarations'):
        tools._redraft(None,'game','f',None)


@pytest.mark.parametrize('imported',[False,True])
@pytest.mark.parametrize('family,source',[
    ('call_arity','void send(int,int,int,int);void f1(){send(0,0,x,y);}'),
    ('struct_byte_offset','typedef struct {int x,y;} S; void f1(){S *p;use(p+20);}'),
    ('switch_call','void f1(){int x;switch(n){case 1:x=2;break;default:x=3;break;}result=send(x,4);}'),
])
def test_new_families_use_normal_mode_judge(imported,family,source):
    from decompnet.app.permute import State
    from tests.test_draft_repairs import setup_repair_net
    from tests.test_permute import AGENT, ProjectStub, ScriptedPermuter
    net=setup_repair_net()
    with net.store.tx() as db:
        db.execute('UPDATE functions SET best_source=?',(source,))
        if family=='call_arity':  # offered only from the target's listing
            db.execute('UPDATE functions SET asm=?',(TWO_ARGUMENTS,))
    if imported:
        net.fork_slug=lambda slug:'fork'
        class Fork(ProjectStub):
            def permuter_header(self,slug,function):return ''
        net.forks=Fork()
    offered=(call_arity(source,'f1',TWO_ARGUMENTS) if family=='call_arity'
             else captured_repairs.variants(source,'f1'))
    expected=next(s for f,s in offered if f==family)
    perm=ScriptedPermuter(net,{expected:0});state=State()
    perm._repair_round(AGENT,net.project_row('game'),state)
    assert state.matched==1
