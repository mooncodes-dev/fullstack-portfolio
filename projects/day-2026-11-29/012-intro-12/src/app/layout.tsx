import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "나의 밤거리 사진 산책 소개 페이지",
  description: "야간 사진 촬영 장소와 촬영 팁을 소개하고, 방문자가 사진에 댓글과 좋아요를 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
