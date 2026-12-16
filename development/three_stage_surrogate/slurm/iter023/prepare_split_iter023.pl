#!/usr/bin/env perl
use strict;
use warnings;
use Digest::SHA qw(sha256_hex);
use JSON::PP;

my $root = '/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness';
my $source = '/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data/splits/member_split.json';
my $historical = '/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter013_abby_jerc_sr_release/runs/unit1/attempt_1/repeated_split_manifest.json';
my $target = "$root/manifests/repeated_split_manifest.json";
die "manifest exists\n" if -e $target;
sub file_sha {
    my ($path) = @_;
    open my $handle, '<', $path or die "$path: $!\n";
    binmode $handle;
    return Digest::SHA->new(256)->addfile($handle)->hexdigest;
}
die "global split identity changed\n" unless file_sha($source) eq '27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936';
die "historical selection split identity changed\n" unless file_sha($historical) eq 'c6ab41f1a9dbb7f49bc24a3654b2798dcd0ee6886aa5cc1d169aaa9045c754c4';
sub read_json {
    my ($path) = @_;
    open my $handle, '<', $path or die "$path: $!\n";
    local $/;
    return decode_json(<$handle>);
}
my $source_json = read_json($source);
my @dev = @{$source_json->{development_member_ids_ranked}};
my %fixed = map { $_ => 1 } @{$source_json->{fixed_test_member_ids_ranked}};
die "population invalid\n" unless @dev == 819 && keys(%fixed) == 205;
my $historical_json = read_json($historical);
my %previous = map {
    join(',', sort @{$historical_json->{splits}[$_]{validation_member_ids}}) => 1
} 0 .. 4;
my (@splits, @extras, $salt);
for ($salt = 0; $salt <= 1000; ++$salt) {
    @splits = ();
    @extras = ();
    for my $round (0 .. 3) {
        my @ordered = sort {
            sha256_hex("iter023-v1|20261202|$salt|$round|$a") cmp sha256_hex("iter023-v1|20261202|$salt|$round|$b")
        } @dev;
        my @groups = ();
        for my $fold (0 .. 3) {
            push @groups, [@ordered[$fold * 164 .. ($fold + 1) * 164 - 1]];
        }
        push @groups, [@ordered[656 .. 818]];
        my %seen_extra = map { $_ => 1 } @extras;
        my ($extra) = grep { !$seen_extra{$_} } @ordered[0 .. 655];
        push @extras, $extra;
        push @{$groups[4]}, $extra;
        for my $fold (0 .. 4) {
            my @validation = @{$groups[$fold]};
            my %validation = map { $_ => 1 } @validation;
            my @train = grep { !$validation{$_} } @dev;
            die "fold population invalid\n" unless @validation == 164 && @train == 655;
            push @splits, {split_id => $round * 5 + $fold, round => $round, fold => $fold,
                           train_member_ids => \@train, validation_member_ids => \@validation};
        }
    }
    last unless grep { $previous{join(',', sort @{$_->{validation_member_ids}})} } @splits;
}
die "no-reuse search exhausted\n" if $salt > 1000;
my %appearances;
$appearances{$_}++ for map { @{$_->{validation_member_ids}} } @splits;
my ($four, $five) = (0, 0);
for my $member (@dev) {
    ++$four if $appearances{$member} == 4;
    ++$five if $appearances{$member} == 5;
    die "member appearance invalid\n" unless $appearances{$member} == 4 || $appearances{$member} == 5;
    die "fixed-test contamination\n" if $fixed{$member};
}
die "appearance inventory invalid\n" unless $four == 815 && $five == 4;
my $payload = {
    schema => 'three-stage-iter023-balanced-splits-v1', seed => '20261202', salt => $salt,
    algorithm => 'SHA256-sort four rounds; five fold sizes 164,164,164,164,163 plus distinct extra to last fold; train is development-ranked complement',
    source_global_split_sha256 => '27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936',
    excluded_iter022_validation_split_ids => [0, 1, 2, 3, 4],
    sites => ['ABBY', 'JERC', 'OSBS', 'SOAP'], rounds => 4,
    validation_appearance_counts => {four => 815, five => 4},
    extra_member_ids => \@extras, splits => \@splits,
};
open my $out, '>', $target or die "$target: $!\n";
print $out JSON::PP->new->canonical(1)->pretty(1)->encode($payload);
close $out or die "$target: $!\n";
print "$target\n";
